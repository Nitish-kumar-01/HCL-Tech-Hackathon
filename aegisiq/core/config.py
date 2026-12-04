"""core/config.py - every tunable rule and runtime setting lives here (policy as data)."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data" / "raw"))
STORE_PATH = Path(os.getenv("STORE_PATH", BASE_DIR / "data" / "store.json"))
AUDIT_DB_PATH = Path(os.getenv("AUDIT_DB_PATH", BASE_DIR / "data" / "audit.db"))
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none")
GUARD_SEMANTIC = os.getenv("GUARD_SEMANTIC", "false").lower() == "true"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

SENSITIVITY = {
    "Public Internal": 0,
    "Internal": 1,
    "Confidential": 2,
    "Highly Confidential": 3,
}
LEVEL_NAME = {v: k for k, v in SENSITIVITY.items()}

# Role-scope ceilings (None = no access). allowed_types restricts own-department doc types.
ACCESS_POLICY = {
    "department": {"own_max": 3, "other_max": 0, "allowed_types": None},
    "department_limited": {"own_max": 1, "other_max": None, "allowed_types": None},
    "department_ops": {
        "own_max": 2,
        "other_max": 0,
        "allowed_types": {"Operational Note", "Procedure", "FAQ", "Guideline"},
    },
    "cross_department": {"own_max": 3, "other_max": 3, "allowed_types": None},
    "none": {"own_max": None, "other_max": None, "allowed_types": None},
}

# Reconcile inconsistent labels across duplicate rows by taking the strictest label seen.
RECONCILE_SENSITIVITY = "max"

# Body text phrases that enforce a minimum sensitivity floor regardless of label.
CONTENT_SENSITIVITY_HINTS = {
    r"\bconfidential\b": 2,
    r"\blegal hold\b": 2,
    r"\bbank[- ]detail": 2,
}

# Content-based topic classification (row titles and Applicability labels are unreliable).
TOPIC_KEYWORDS = {
    "Travel & Expense": ["airfare", "hotel", "receipt", "expense report", "reimburs"],
    "Leave & Attendance": ["annual leave", "emergency leave"],
    "Recruitment": ["interview", "candidate", "panel consensus"],
    "Budgeting": ["budget owner", "variance", "cost center", "forecast submissions"],
    "Accounts Payable": ["supplier invoice", "bank-detail"],
    "Discount Approval": ["discount"],
    "Pipeline": ["pipeline", "opportunit", "close date"],
    "Contracts": ["clause playbook", "contract"],
    "Privacy": ["personal data", "legitimate purpose"],
    "Legal Hold": ["legal hold"],
    "Release Management": ["production release", "production change", "rollback", "peer review"],
    "Data Protection": ["encrypt", "secrets must not"],
    "Access Management": ["access", "privilege"],
    "Incident Management": ["incident"],
    "Endpoint & Phishing": ["phishing", "device", "endpoint"],
    "Supplier Risk": ["due diligence", "supplier performance"],
    "Procurement Controls": ["purchase orders must", "splitting purchases"],
    "Business Continuity": ["continuity"],
    "Quality": ["quality issues", "root-cause"],
    "Marketing Content": ["campaign", "brand", "customer contact lists", "market research"],
}

DEFECT_PENALTIES = {
    "NO_OWNER": 0.15,
    "NO_AUTHORITY": 0.25,
    "OUTDATED_REF": 0.20,
    "DUPLICATE_VERSION": 0.10,
    "THRESHOLD_CONFLICT": 0.25,
    "PENDING_CLARIFICATION": 0.15,
    "AMBIGUOUS_ROLES": 0.10,
    "NO_EFFECTIVE_DATE": 0.20,
    "INJECTION": 0.35,
}

TRUST_FLAG_BASE = {
    "Trusted": 1.0,
    "Needs Review": 0.75,
    "Authority Unclear": 0.65,
    "Untrusted Content Detected": 0.50,
    None: 0.60,
}

TRUST_TIER_THRESHOLDS = {"VERIFIED": 0.80, "CAUTION": 0.45}

PROVIDER_ENV_KEYS = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


def validate_env() -> dict[str, str]:
    """Validate runtime environment settings and fail closed to extractive mode if keys are missing."""
    provider = os.getenv("LLM_PROVIDER", LLM_PROVIDER).lower()
    if provider not in {"none", *PROVIDER_ENV_KEYS}:
        provider = "none"
    key_env = PROVIDER_ENV_KEYS.get(provider)
    if key_env and not os.getenv(key_env):
        provider = "none"
    return {"llm_provider": provider, "data_dir": str(DATA_DIR)}
