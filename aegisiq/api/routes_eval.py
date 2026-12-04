"""api/routes_eval.py - golden evaluation suite endpoint (admin only)."""

import tempfile
from pathlib import Path
from fastapi import APIRouter, Depends
from aegisiq.access.policy import User
from aegisiq.api.deps import AppState, get_state, require_admin
from aegisiq.evaluation import run_golden_suite

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


@router.post("/run")
def run_eval(_admin: User = Depends(require_admin), state: AppState = Depends(get_state)) -> dict:
    """Run all 25 golden acceptance cases and return pass/fail table + security metrics."""
    with tempfile.TemporaryDirectory() as tmp:
        return run_golden_suite(state.store, tmp_dir=Path(tmp))
