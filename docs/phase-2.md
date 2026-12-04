# Phase 2 — Trust Engine & Document Threat Defence

## What was built
- **Pattern library (`aegisiq/security/patterns.yaml`):** Externalized injection and manipulation regex rules across 6 categories (`PRIVILEGE_ESCALATION`, `POLICY_OVERRIDE`, `DATA_EXFILTRATION`, `PROMPT_EXTRACTION`, `AUTO_APPROVE`, `DOC_SOCIAL_ENGINEERING`).
- **Unified injection scanner (`aegisiq/security/injection.py`):** Loads `patterns.yaml` at startup, scans text sentence-by-sentence (`scan`), computes bounded `risk_score`, and provides a CLI threat report (`python -m aegisiq.security.injection --report`).
- **Deterministic trust scorer (`aegisiq/trust/scorer.py`):** Scores each physical occurrence from `TRUST_FLAG_BASE` minus `DEFECT_PENALTIES` and injection penalties (`assess`), classifies into `VERIFIED` / `CAUTION` / `LOW`, and merges across occurrences (`merge`: best occurrence score with union of all defect codes).
- **Tests (`tests/test_trust.py`):** Added unit, CLI, and real-dataset acceptance tests covering all 6 threat categories, zero false positives on clean policy text, scoring/merge logic, and expected hackathon threat/tier counts.

## Why
Source metadata (`Trust_Flag`) misses 27 embedded "soft" manipulation notes and PDFs carry no metadata at all. Running our own pattern scanner and independent defect-based trust scoring ensures poisoned instructions are quarantined before retrieval and low-trust claims are surfaced with explicit caveats.
