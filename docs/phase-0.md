# Phase 0 — Foundation

## What was built
- **Repository layout (§6.2):** Created the `aegisiq/` package tree (`core`, `ingestion`, `security`, `trust`, `access`, `retrieval`, `knowledge`, `interaction`, `answering`, `audit`, `api`, `pipeline.py`), `frontend/` placeholders, `data/raw/`, `docs/`, and `tests/`.
- **Packaging & environment:** Added `requirements.txt`, `pyproject.toml`, `.env.example`, `.gitignore`, and `README.md`.
- **Policy as data (`aegisiq/core/config.py`):** Centralized sensitivity levels, RBAC/ABAC access ceilings, sensitivity reconciliation rules, content sensitivity hints, topic keyword mappings, defect penalties, and runtime environment settings.
- **Domain schemas (`aegisiq/core/models.py`):** Implemented Pydantic v2 models (`User`, `Occurrence`, `TrustAssessment`, `KnowledgeUnit`, `ChatRequest`, `ChatResponse`, `AuditEvent`) and the 8-state `ResponseStatus` enum (`ANSWERED`, `CLARIFY`, `DENIED_SCOPE`, `NO_ACCESS`, `ACCOUNT_DISABLED`, `REFUSED`, `NO_ANSWER`, `CONFLICT`).
- **Errors & logging (`aegisiq/core/errors.py`, `aegisiq/core/logging.py`):** Added typed fail-closed domain exceptions and a single-line JSON structured logger.
- **API & tests (`aegisiq/api/main.py`, `tests/conftest.py`, `tests/test_foundation.py`):** Exposed `GET /health` returning `{"ok": true}` and added foundation unit/API tests.

## Why
Establishing clean module boundaries, centralized policy configuration, and typed contracts upfront lets Phases 1–9 plug directly into the skeleton without structural refactoring.

## Verification
- `pytest -q` passes (`tests/test_foundation.py`).
- `GET /health` via `uvicorn aegisiq.api.main:app` returns `{"ok": true}`.
