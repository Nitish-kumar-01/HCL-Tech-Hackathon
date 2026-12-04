"""api/routes_admin.py - Enterprise Administrator routes for threats, conflicts, trust, uploads, audit, and eval."""

from collections import Counter
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
from aegisiq.access import stewardship
from aegisiq.access.policy import User
from aegisiq.api.deps import AppState, get_state, require_admin
from aegisiq.core.config import LEVEL_NAME
from aegisiq.core.errors import IngestionError
from aegisiq.ingestion.uploads import ingest_upload
from aegisiq.knowledge.conflicts import declared_conflicts, variant_conflicts

router = APIRouter(prefix="/api", tags=["admin"])


class ResolveConflictRequest(BaseModel):
    conflict_id: str
    winner_uid: str


class SensitivityOverrideRequest(BaseModel):
    uid: str
    sensitivity: int | str
    department: str | None = None
    reason: str = ""


@router.get("/admin/threats")
def get_threats(_admin: User = Depends(require_admin), state: AppState = Depends(get_state)) -> dict:
    items = state.store.all_threats()
    return {"total": len(items), "items": items}


@router.get("/admin/conflicts")
def get_conflicts(_admin: User = Depends(require_admin), state: AppState = Depends(get_state)) -> dict:
    units = state.store.snapshot_units()
    return {
        "variant": variant_conflicts(units),
        "declared": declared_conflicts(units),
        "resolved": state.store.resolved_conflicts,
    }


@router.post("/admin/conflicts/resolve")
def resolve_conflict(payload: ResolveConflictRequest, admin: User = Depends(require_admin), state: AppState = Depends(get_state)) -> dict:
    if payload.winner_uid not in state.store.snapshot_units():
        raise HTTPException(status_code=404, detail="Winner unit not found.")
    entry = state.store.resolve_conflict(payload.conflict_id, payload.winner_uid, admin.user_id)
    state.audit.log_admin(admin, "CONFLICT_RESOLVED", payload.conflict_id, f"winner={payload.winner_uid}")
    return entry


@router.get("/admin/trust")
def get_trust(_admin: User = Depends(require_admin), state: AppState = Depends(get_state)) -> dict:
    units = state.store.snapshot_units().values()
    tiers = Counter(u.trust.tier if u.trust else "CAUTION" for u in units)
    defects = Counter(d for u in units for o in u.occurrences for d in o.defects)
    sens_by_dept: dict[str, dict[str, int]] = {}
    inconsistent_labels = []
    for u in units:
        dept_map = sens_by_dept.setdefault(u.department, {})
        lvl = LEVEL_NAME.get(u.sensitivity, "Confidential")
        dept_map[lvl] = dept_map.get(lvl, 0) + 1
        seen_labels = sorted({o.sensitivity_label for o in u.occurrences if o.sensitivity_label})
        if len(seen_labels) > 1:
            inconsistent_labels.append({"uid": u.uid, "department": u.department, "topic": u.topic, "labels": seen_labels})
    return {
        "total_units": sum(tiers.values()),
        "tiers": dict(tiers),
        "defects": dict(defects),
        "sensitivity_by_department": sens_by_dept,
        "inconsistent_labels": inconsistent_labels,
    }


@router.post("/admin/sensitivity")
def override_sensitivity(payload: SensitivityOverrideRequest, admin: User = Depends(require_admin), state: AppState = Depends(get_state)) -> dict:
    units = state.store.snapshot_units()
    if payload.uid not in units:
        raise HTTPException(status_code=404, detail="Knowledge unit not found.")
    entry = stewardship.set_sensitivity(payload.uid, payload.sensitivity, admin, path=state.store.overrides_path, reason=payload.reason)
    if payload.department:
        entry = stewardship.set_department(payload.uid, payload.department, admin, path=state.store.overrides_path)
    stewardship.apply_overrides(state.store.units, path=state.store.overrides_path)
    state.store.save_snapshot()
    state.audit.log_admin(admin, "STEWARD_OVERRIDE", payload.uid, f"sensitivity={entry.get('sensitivity_label')}")
    return entry


@router.post("/admin/upload")
async def upload_document(file: UploadFile = File(...), admin: User = Depends(require_admin), state: AppState = Depends(get_state)) -> dict:
    content = await file.read()
    try:
        report = ingest_upload(file.filename or "upload.txt", content, state.store)
    except IngestionError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    state.audit.log_admin(admin, "UPLOAD_INGESTED", report["uid"], f"file={file.filename}")
    return report


@router.get("/admin/audit")
def get_audit(
    user_id: str | None = Query(None),
    decision: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _admin: User = Depends(require_admin),
    state: AppState = Depends(get_state),
) -> dict:
    return state.audit.query(user_id=user_id, decision=decision, limit=limit, offset=offset)
