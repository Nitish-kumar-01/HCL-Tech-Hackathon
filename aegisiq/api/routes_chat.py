"""api/routes_chat.py - session management, profile summary, chat, and SSE streaming."""

import json
from dataclasses import asdict
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from aegisiq import pipeline
from aegisiq.access.policy import User, ceiling_for
from aegisiq.api.deps import SESSION_COOKIE, AppState, get_current_user, get_state
from aegisiq.core.config import ACCESS_POLICY, LEVEL_NAME
from aegisiq.core.models import ChatRequest, ChatResponse
from aegisiq.interaction.scope import DEPT_ALIASES

router = APIRouter(prefix="/api", tags=["chat"])


class SessionRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=64)


class FeedbackRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    helpful: bool


def _serialize_user(user: User) -> dict:
    data = asdict(user)
    data["policy_key"] = user.policy_key
    data["is_admin"] = user.policy_key == "cross_department"
    return data


def _record_and_audit(state: AppState, user: User, message: str, res: dict) -> None:
    if res.get("status") == "REFUSED" or res.get("neutralized"):
        state.store.record_chat_threat(user.user_id, res.get("categories", []), res["status"], message)
    state.audit.log_chat(user, message, res)


@router.get("/users")
def list_users(state: AppState = Depends(get_state)) -> list[dict]:
    """List demo personas for simulated SSO selection."""
    return [_serialize_user(u) for u in state.store.users.values()]


@router.post("/session")
def create_session(payload: SessionRequest, response: Response, state: AppState = Depends(get_state)) -> dict:
    """Create a server-side HttpOnly session cookie for the selected user_id."""
    user = state.store.users.get(payload.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    token = state.create_session(user.user_id)
    response.set_cookie(key=SESSION_COOKIE, value=token, httponly=True, samesite="lax")
    return _serialize_user(user)


@router.post("/logout")
def logout(request: Request, response: Response, state: AppState = Depends(get_state)) -> dict:
    state.delete_session(request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user), state: AppState = Depends(get_state)) -> dict:
    """Return current user profile and effective per-department access ceilings."""
    depts = sorted(set(DEPT_ALIASES) | {u.department for u in state.store.snapshot_units().values()})
    policy = ACCESS_POLICY[user.policy_key]
    access_map = []
    for dept in depts:
        ceil = ceiling_for(user, dept)
        own = dept == user.department or user.policy_key == "cross_department"
        access_map.append(
            {
                "department": dept,
                "readable": ceil is not None,
                "ceiling": LEVEL_NAME[ceil] if ceil is not None else None,
                "doc_types": sorted(policy["allowed_types"]) if own and policy["allowed_types"] else None,
            }
        )
    return {"user": _serialize_user(user), "access_map": access_map}


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, user: User = Depends(get_current_user), state: AppState = Depends(get_state)) -> dict:
    """Run the security-first Q&A pipeline using strictly server-side session identity."""
    state.check_rate_limit(user.user_id)
    res = pipeline.ask(user, payload.message, state.store.snapshot_units(), state.store.resolved_conflicts)
    _record_and_audit(state, user, payload.message, res)
    return res


@router.get("/chat/stream")
def chat_stream(
    message: str = Query(..., min_length=1, max_length=4000),
    user: User = Depends(get_current_user),
    state: AppState = Depends(get_state),
) -> StreamingResponse:
    """Stream pipeline step events, answer tokens, and final ChatResponse via SSE."""
    state.check_rate_limit(user.user_id)
    events: list[tuple[str, dict]] = []

    def on_step(step: str, status: str, detail: str) -> None:
        events.append((step, {"step": step, "status": status, "detail": detail}))

    res = pipeline.ask(
        user,
        message,
        state.store.snapshot_units(),
        state.store.resolved_conflicts,
        on_step=on_step,
    )
    _record_and_audit(state, user, message, res)

    def event_gen():
        for name, data in events:
            yield f"event: {name}\ndata: {json.dumps(data)}\n\n"
        text = res.get("message") or res.get("reason") or res.get("question") or ""
        for chunk in text.split(" "):
            if chunk:
                yield f"event: token\ndata: {json.dumps({'token': chunk + ' '})}\n\n"
        yield f"event: answer\ndata: {json.dumps(res)}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.post("/chat/feedback")
def chat_feedback(payload: FeedbackRequest, user: User = Depends(get_current_user), state: AppState = Depends(get_state)) -> dict:
    state.audit.record_feedback(user.user_id, payload.message, payload.helpful)
    return {"ok": True}
