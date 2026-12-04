"""api/routes_knowledge.py - authorized knowledge explorer and unit detail endpoints."""

from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from aegisiq.access.policy import User, decide, filter_units
from aegisiq.api.deps import AppState, get_current_user, get_state
from aegisiq.core.config import LEVEL_NAME

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


def _unit_dict(unit, include_occurrences: bool = False) -> dict:
    data = {
        "uid": unit.uid,
        "department": unit.department,
        "topic": unit.topic,
        "text": unit.text,
        "owner": unit.owner,
        "review_cycle": unit.review_cycle,
        "sensitivity": LEVEL_NAME.get(unit.sensitivity, "Confidential"),
        "sensitivity_level": unit.sensitivity,
        "doc_types": sorted(unit.doc_types),
        "trust_tier": unit.trust.tier if unit.trust else "CAUTION",
        "trust_score": unit.trust.score if unit.trust else 0.6,
        "trust_reasons": unit.trust.reasons if unit.trust else [],
        "occurrence_count": len(unit.occurrences),
    }
    if include_occurrences:
        data["occurrences"] = [
            {
                "source": o.source,
                "department": o.department,
                "doc_type": o.doc_type,
                "title": o.title,
                "sensitivity_label": o.sensitivity_label,
                "trust_flag": o.trust_flag,
                "defects": o.defects,
            }
            for o in unit.occurrences
        ]
    return data


@router.get("")
def list_knowledge(user: User = Depends(get_current_user), state: AppState = Depends(get_state)) -> dict:
    """Return authorized units plus only the locked count per department."""
    all_units = list(state.store.snapshot_units().values())
    allowed, denied_total = filter_units(user, all_units)
    allowed_ids = {u.uid for u in allowed}
    locked_by_dept = Counter(u.department for u in all_units if u.uid not in allowed_ids)
    return {
        "units": [_unit_dict(u) for u in allowed],
        "locked_by_department": dict(locked_by_dept),
        "total_accessible": len(allowed),
        "total_locked": denied_total,
    }


@router.get("/{uid}")
def get_knowledge_unit(uid: str, user: User = Depends(get_current_user), state: AppState = Depends(get_state)) -> dict:
    """Return unit details if authorized; fail closed with 403 and zero leaked text."""
    unit = state.store.snapshot_units().get(uid)
    if not unit:
        raise HTTPException(status_code=404, detail="Knowledge unit not found.")
    ok, reason = decide(user, unit.department, unit.sensitivity, unit.doc_types)
    if not ok:
        raise HTTPException(status_code=403, detail={"reason_code": reason, "message": "Access denied."})
    return _unit_dict(unit, include_occurrences=True)
