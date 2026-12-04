"""access/stewardship.py - admin sensitivity/department overrides persisted to JSON."""

import json
from datetime import datetime, timezone
from pathlib import Path
from aegisiq.access.policy import User
from aegisiq.core.config import BASE_DIR, LEVEL_NAME, SENSITIVITY
from aegisiq.core.errors import AccessDeniedError
from aegisiq.core.logging import get_logger

DEFAULT_OVERRIDES_PATH = BASE_DIR / "data" / "overrides.json"
logger = get_logger("aegisiq.stewardship")


def _require_admin(actor: User) -> None:
    if actor.policy_key != "cross_department":
        raise AccessDeniedError("Only Enterprise Administrators may modify stewardship overrides.")


def _parse_sensitivity(value: int | str) -> int:
    if isinstance(value, str):
        if value in SENSITIVITY:
            return SENSITIVITY[value]
        raise ValueError(f"Unknown sensitivity label: {value}")
    if value not in LEVEL_NAME:
        raise ValueError(f"Invalid sensitivity level: {value}")
    return value


def load_overrides(path: Path = DEFAULT_OVERRIDES_PATH) -> dict[str, dict]:
    """Load persisted steward overrides keyed by KnowledgeUnit uid."""
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_overrides(overrides: dict[str, dict], path: Path = DEFAULT_OVERRIDES_PATH) -> None:
    """Persist steward overrides atomically to JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(overrides, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def set_sensitivity(
    uid: str,
    sensitivity: int | str,
    actor: User,
    path: Path = DEFAULT_OVERRIDES_PATH,
    reason: str = "",
) -> dict:
    """Set and persist an official sensitivity override for `uid` (admin only)."""
    _require_admin(actor)
    level = _parse_sensitivity(sensitivity)
    overrides = load_overrides(path)
    entry = overrides.get(uid, {})
    entry.update(
        {
            "sensitivity": level,
            "sensitivity_label": LEVEL_NAME[level],
            "updated_by": actor.user_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
        }
    )
    overrides[uid] = entry
    save_overrides(overrides, path)
    logger.info(
        "steward sensitivity override",
        extra={"uid": uid, "sensitivity": level, "actor": actor.user_id, "reason": reason},
    )
    return entry


def set_department(
    uid: str,
    department: str,
    actor: User,
    path: Path = DEFAULT_OVERRIDES_PATH,
) -> dict:
    """Assign an official department to an unassigned unit (admin only)."""
    _require_admin(actor)
    overrides = load_overrides(path)
    entry = overrides.get(uid, {})
    entry.update(
        {
            "department": department.strip(),
            "updated_by": actor.user_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    overrides[uid] = entry
    save_overrides(overrides, path)
    logger.info(
        "steward department override",
        extra={"uid": uid, "department": department, "actor": actor.user_id},
    )
    return entry


def apply_overrides(units: dict, path: Path = DEFAULT_OVERRIDES_PATH) -> dict:
    """Apply persisted steward overrides onto an ingested KnowledgeUnit dict."""
    overrides = load_overrides(path)
    for uid, entry in overrides.items():
        if uid not in units:
            continue
        unit = units[uid]
        if "sensitivity" in entry:
            unit.sensitivity = int(entry["sensitivity"])
        if "department" in entry:
            unit.department = entry["department"]
    return units
