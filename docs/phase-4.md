# Phase 4 — Retrieval & Grounded Answers

## What was built
- **BM25 Search (`aegisiq/retrieval/search.py`):** Dependency-free stemmed BM25 ranker built per request strictly over pre-authorized units, plus `filter_hits` (`score >= 2.0` and `>= 45%` of top hit).
- **Scope inference (`aegisiq/interaction/scope.py`):** Infers target departments and topics from natural-language questions (`relevant_units`) to detect out-of-scope queries and focus retrieval.
- **Prompts & LLM adapter (`aegisiq/answering/prompts.py`, `aegisiq/answering/llm.py`):** Appendix A grounded system prompt and pluggable provider adapter (`none` extractive default, plus `openai`, `anthropic`, `gemini` via `httpx` with fail-closed fallback).
- **Output guard & composer (`aegisiq/answering/output_guard.py`, `aegisiq/answering/composer.py`):** Validates citations against authorized unit IDs, verifies numeric thresholds against cited text, blocks forbidden phrases, groups sections by department, separates `LOW`-tier items into `unverified`, and attaches `more_restricted_sources`.
- **Pipeline & tests (`aegisiq/pipeline.py`, `tests/test_retrieval.py`):** Wired authorization-before-retrieval flow and added synthetic + real-dataset acceptance tests.

## Why
Indexing only authorized units guarantees unauthorized policies can never influence ranking or reach any LLM, while `output_guard` acts as a final deterministic check against hallucinated numbers, leaked phrases, or invalid citations.
