"""api/main.py - FastAPI entrypoint mounting health, API routes, security headers, and SPA static files."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from aegisiq.api.deps import AppState
from aegisiq.api.routes_admin import router as admin_router
from aegisiq.api.routes_chat import router as chat_router
from aegisiq.api.routes_eval import router as eval_router
from aegisiq.api.routes_knowledge import router as knowledge_router
from aegisiq.core.config import BASE_DIR, validate_env
from aegisiq.core.logging import get_logger

logger = get_logger("aegisiq.api")


@asynccontextmanager
async def lifespan(application: FastAPI):
    env_info = validate_env()
    if not hasattr(application.state, "aegisiq"):
        state = AppState()
        state.store.load_from_disk()
        application.state.aegisiq = state
        logger.info("AegisIQ store initialized", extra={**env_info, "units": len(state.store.units), "users": len(state.store.users)})
    yield


app = FastAPI(
    title="AegisIQ",
    version="0.1.0",
    description="Enterprise Knowledge Intelligence & Secure AI Assistant",
    lifespan=lifespan,
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self';"
    )
    return response


@app.get("/health")
def health() -> dict[str, bool]:
    """Liveness probe."""
    return {"ok": True}


app.include_router(chat_router)
app.include_router(knowledge_router)
app.include_router(admin_router)
app.include_router(eval_router)

frontend_dir = BASE_DIR / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
