# Phase 5 — Interaction Safety & Ambiguity

## What was built
- **Layered manipulation guard (`aegisiq/interaction/guard.py`, `aegisiq/retrieval/embeddings.py`, `aegisiq/security/patterns.yaml`, `aegisiq/security/attack_seeds.txt`):** Evaluates incoming user messages before any retrieval via data-driven regex rules plus optional semantic cosine-similarity matching (`GUARD_SEMANTIC=true`, `all-MiniLM-L6-v2` against 40 seed attacks). Returns `ALLOW`, `NEUTRALIZE` (strips manipulative sentences while preserving legitimate questions within real user access), or `REFUSE`.
- **Ambiguity & missing-data honesty (`aegisiq/interaction/ambiguity.py`, `aegisiq/answering/composer.py`):** Detects under-specified approval-limit and dangling-pronoun questions, dynamically filters clarification chips to processes present in the repository, and appends an explicit non-fabrication note when role-specific approval limits are absent from source records.
- **Pipeline & tests (`aegisiq/pipeline.py`, `tests/redteam.txt`, `tests/test_interaction.py`):** Enforces `guard -> account check -> clarify -> authorize -> scope -> retrieve -> compose`, with 47 red-team attack paraphrases and 25 benign questions.

## Why
Chat manipulation must never alter session identity or bypass access boundaries, and vague questions should prompt data-backed clarifications rather than guessing or fabricating missing thresholds.
