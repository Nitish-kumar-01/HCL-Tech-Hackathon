# Phase 3 — Access Control

## What was built
- **Deterministic RBAC+ABAC (`aegisiq/access/policy.py`):** Implemented `User.policy_key` (handling en-dash/hyphen scope strings and disabled/unscoped accounts), `ceiling_for`, `decide` (returning `(allowed, reason_code)` for `OK`, `ACCOUNT_DISABLED`, `OUT_OF_SCOPE`, `SENSITIVITY_ABOVE_CEILING`, `DOC_TYPE_RESTRICTED`), and `filter_units` (returning allowed units + only the count of denied units). Unassigned/unknown departments fail closed to admin-only.
- **Data stewardship overrides (`aegisiq/access/stewardship.py`):** Implemented admin-only `set_sensitivity`, `set_department`, atomic JSON persistence (`data/overrides.json`), and `apply_overrides` with structured audit logging.
- **Tests (`tests/test_access.py`):** Added table-driven access-matrix tests, steward relabel persistence & admin enforcement tests, and a property test across all users × departments × sensitivities × doc types.

## Why
Authorization runs deterministically in Python before retrieval or any LLM sees text. Strict sensitivity reconciliation defaults to fail closed, while stewardship overrides let an Enterprise Administrator safely reclassify verified units without weakening global defaults.
