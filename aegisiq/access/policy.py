"""access/policy.py - deterministic RBAC+ABAC. Runs BEFORE retrieval/LLM."""

from dataclasses import dataclass
from aegisiq.core.config import ACCESS_POLICY

SCOPE_TO_POLICY = {
    "Cross-department": "cross_department",
    "Finance - limited": "department_limited",
    "Engineering - operational": "department_ops",
}


@dataclass(frozen=True)
class User:
    """Authenticated user session profile."""

    user_id: str
    name: str
    department: str
    role: str
    access_scope: str | None
    status: str

    @property
    def policy_key(self) -> str:
        if self.status != "Active" or not self.access_scope:
            return "none"
        normalized = self.access_scope.strip().replace("–", "-").replace("—", "-")
        if normalized.lower() == "none":
            return "none"
        return SCOPE_TO_POLICY.get(normalized, "department")


def ceiling_for(user: User, unit_department: str) -> int | None:
    """Return the user's maximum allowed sensitivity for `unit_department`, or None."""
    if user.policy_key == "none":
        return None
    if unit_department in {"UNASSIGNED", "UNKNOWN"} and user.policy_key != "cross_department":
        return None
    policy = ACCESS_POLICY[user.policy_key]
    own = unit_department == user.department or user.policy_key == "cross_department"
    return policy["own_max"] if own else policy["other_max"]


def decide(user: User, unit_department: str, unit_sensitivity: int, doc_types=None) -> tuple[bool, str]:
    """Return (allowed, reason_code) deterministically before any search or LLM call."""
    if user.policy_key == "none":
        return False, "ACCOUNT_DISABLED"
    policy = ACCESS_POLICY[user.policy_key]
    own = unit_department == user.department or user.policy_key == "cross_department"
    ceiling = ceiling_for(user, unit_department)
    if ceiling is None:
        return False, "OUT_OF_SCOPE"
    if unit_sensitivity > ceiling:
        return False, "SENSITIVITY_ABOVE_CEILING"
    if own and policy["allowed_types"] and not (set(doc_types or ()) & policy["allowed_types"]):
        return False, "DOC_TYPE_RESTRICTED"
    return True, "OK"


def filter_units(user: User, units) -> tuple[list, int]:
    """Return (allowed_units, denied_count); never expose denied titles or text."""
    allowed, denied = [], 0
    for unit in units:
        ok, _ = decide(user, unit.department, unit.sensitivity, unit.doc_types)
        if ok:
            allowed.append(unit)
        else:
            denied += 1
    return allowed, denied
