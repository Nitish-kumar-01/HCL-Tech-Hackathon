"""api/deps.py - server-side session lookup, rate limiting, and FastAPI dependencies."""

import secrets
import threading
import time
from fastapi import Depends, HTTPException, Request, status
from aegisiq.access.policy import User
from aegisiq.audit.logger import AuditLogger
from aegisiq.core.config import AUDIT_DB_PATH
from aegisiq.knowledge.store import KnowledgeStore

SESSION_COOKIE = "aegisiq_session"


class AppState:
    """Container for shared KnowledgeStore, AuditLogger, sessions, and rate limiter."""

    def __init__(self, store: KnowledgeStore | None = None, audit: AuditLogger | None = None) -> None:
        self.store = store or KnowledgeStore()
        self.audit = audit or AuditLogger(AUDIT_DB_PATH)
        self.sessions: dict[str, str] = {}
        self._rate_buckets: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def create_session(self, user_id: str) -> str:
        token = secrets.token_urlsafe(24)
        with self._lock:
            self.sessions[token] = user_id
        return token

    def delete_session(self, token: str | None) -> None:
        if token:
            with self._lock:
                self.sessions.pop(token, None)

    def check_rate_limit(self, user_id: str, limit: int = 30, window_s: float = 60.0) -> None:
        now = time.monotonic()
        with self._lock:
            bucket = [t for t in self._rate_buckets.get(user_id, []) if now - t < window_s]
            if len(bucket) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please wait a moment before sending more messages.",
                )
            bucket.append(now)
            self._rate_buckets[user_id] = bucket


def get_state(request: Request) -> AppState:
    """Fetch initialized AppState from the FastAPI application instance."""
    return request.app.state.aegisiq


def get_current_user(request: Request, state: AppState = Depends(get_state)) -> User:
    """Resolve authenticated User strictly from the server-side HttpOnly session cookie."""
    token = request.cookies.get(SESSION_COOKIE)
    user_id = state.sessions.get(token) if token else None
    user = state.store.users.get(user_id) if user_id else None
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated session belongs to an Enterprise Administrator."""
    if user.policy_key != "cross_department":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Enterprise Administrator access required.")
    return user
