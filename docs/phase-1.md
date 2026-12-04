# Phase 1 — Ingestion & Knowledge Model

## What was built
- **Normalizer (`aegisiq/ingestion/normalizer.py`):** Implemented sentence splitting, `Occurrence` and `KnowledgeUnit` dataclasses, metadata extraction (`Record owner`, `Review cycle`), defect code extraction (`NO_OWNER`, `NO_AUTHORITY`, `OUTDATED_REF`, `DUPLICATE_VERSION`, `THRESHOLD_CONFLICT`, `PENDING_CLARIFICATION`, `AMBIGUOUS_ROLES`, `NO_EFFECTIVE_DATE`), body-text topic classification (`infer_topic`), content sensitivity floors (`content_floor`), and SHA-1 deduplication keys (`unit_key`).
- **Loader & CLI (`aegisiq/ingestion/loader.py`):** Implemented `load_users`, `read_pdf_text`, `raw_records` (reading Excel `Enterprise_Repository` with `header=1` + `pdf/*.pdf` with fail-closed Confidential default), `build_units`, and `--report` CLI output.
- **Phase 1 dependency interfaces:** Added `User` in `aegisiq/access/policy.py`, baseline document injection sanitization in `aegisiq/security/injection.py`, and placeholder `assess`/`merge` in `aegisiq/trust/scorer.py` (to be expanded in Phases 2–3).
- **Tests (`tests/conftest.py`, `tests/test_ingestion.py`):** Added synthetic end-to-end tests covering every ingestion/sanitization/dedupe rule plus real-data acceptance checks (`real_dataset` fixture).

## Why
Raw records repeat 30 core policies across 240 rows with conflicting sensitivity labels, misleading titles, metadata-less PDFs, and embedded manipulation sentences. Normalizing into deduplicated `KnowledgeUnit`s with provenance and fail-closed sensitivity ensures downstream access and retrieval operate on clean canonical facts.
