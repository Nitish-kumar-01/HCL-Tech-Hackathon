# Phase 7 — API Layer

## What was built
- **SQLite audit logger (`aegisiq/audit/logger.py`):** Durable `AuditLogger` storing SHA-256 message hashes, 80-char previews, decisions, reason codes, cited unit IDs, admin actions, and user feedback with paginated filtering.
- **Pipeline events & output verification (`aegisiq/pipeline.py`):** Added step hook emissions (`guard -> clarify -> authorize -> scope -> retrieve -> compose -> verify`) and integrated `output_guard.verify_output` directly into the runtime pipeline.
- **Auth & rate limiting (`aegisiq/api/deps.py`):** Implemented server-side session token store (`HttpOnly; SameSite=Lax` cookie), sliding-window per-user chat rate limiting (30/min), `get_current_user`, and `require_admin`.
- **Thin FastAPI routers (`aegisiq/api/routes_chat.py`, `routes_knowledge.py`, `routes_admin.py`, `main.py`):** Exposed `/api/users`, `/api/session`, `/api/logout`, `/api/me`, `/api/chat`, `/api/chat/stream` (SSE), `/api/chat/feedback`, `/api/knowledge`, `/api/knowledge/{uid}`, `/api/admin/*`, and `/api/eval/run`, plus SPA static mount.
- **Tests (`tests/test_api.py`):** Verified role-injection ignoring, 403 admin isolation, zero-leak 403 knowledge detail, SSE event ordering, upload validation, and audit logging.

## Why
All identity and authorization checks happen server-side via session cookies before hitting domain modules, while SSE pipeline events let the UI display security controls executing in real time.
