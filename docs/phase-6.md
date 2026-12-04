# Phase 6 — Conflicts & Live Ingestion

## What was built
- **Conflict detection (`aegisiq/knowledge/conflicts.py`):** Implemented `variant_conflicts` (same-department near-identical units with sentence-level diff), `declared_conflicts` (`THRESHOLD_CONFLICT` / `DUPLICATE_VERSION`), and `conflicts_for_hits` (filtering so both sides of a conflict must be authorized before appearing in a `ChatResponse`).
- **Thread-safe store (`aegisiq/knowledge/store.py`):** Implemented `KnowledgeStore` with lock-protected atomic unit upserts, snapshot persistence (`data/store.json`), document/chat threat feed aggregation, and conflict resolution tracking.
- **Live upload ingestion (`aegisiq/ingestion/uploads.py`):** Supports `.pdf`, `.txt`, and `.docx` (up to 10 MB), executes the exact Phase 1–2 pipeline (extraction, injection scan, defect check, deduplication, classification with `UNASSIGNED` fallback and `Confidential` floor, conflict detection, atomic index refresh), and returns a step-by-step pipeline report.
- **Pipeline & tests (`aegisiq/pipeline.py`, `tests/test_conflicts.py`):** Attached authorized conflicts to `ask()` responses and added unit + real-dataset tests for conflict cards, fast PDF/DOCX live ingestion, threat sanitization, and `UNASSIGNED` access isolation.

## Why
Disagreeing policy versions must be surfaced side-by-side with owner escalation instead of silently picking a winner, and newly introduced documents must pass through the same security and trust pipeline before becoming searchable.
