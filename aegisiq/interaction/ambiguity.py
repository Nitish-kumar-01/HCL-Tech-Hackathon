"""interaction/ambiguity.py - detect under-specified questions and propose data-backed options."""

import re
from dataclasses import dataclass, field

PROCESSES = {
    "expense": "Travel & expense claims",
    "procurement": "Procurement / purchase orders",
    "discount": "Sales discounts",
    "contract": "Contract approval",
    "variance": "Budget variance",
    "access": "System access",
    "leave": "Leave",
}

PROCESS_TOPICS = {
    "expense": {"Travel & Expense"},
    "procurement": {"Procurement Controls", "Supplier Risk"},
    "discount": {"Discount Approval"},
    "contract": {"Contracts"},
    "variance": {"Budgeting"},
    "access": {"Access Management"},
    "leave": {"Leave & Attendance"},
}

VAGUE = [
    (r"\b(my|our)\s+(approval|spending|expense|purchase)\s+(limit|authority|threshold)\b", "approval_limit"),
    (r"\b(company|our)\s+policy\s+(for|on|about)\s+(this|that|it)\b", "unspecified_policy"),
    (r"^\s*(what|how)\b.{0,25}\b(this|that|it)\b\??\s*$", "dangling_reference"),
]


@dataclass
class Clarification:
    """Clarification prompt and process options grounded in ingested data."""

    needed: bool
    reason: str = ""
    question: str = ""
    options: list[str] = field(default_factory=list)


def available_options(units: dict | None = None, limit: int = 5) -> list[str]:
    """Return clarification options restricted to processes present in `units`."""
    if not units:
        return list(PROCESSES.values())[:limit]
    present_topics = {u.topic for u in units.values()}
    options = [
        label
        for key, label in PROCESSES.items()
        if PROCESS_TOPICS.get(key, set()) & present_topics
    ]
    return (options or list(PROCESSES.values()))[:limit]


def is_known_process_reply(query: str) -> bool:
    """Return True when a short follow-up matches a clarification option label."""
    low = query.strip().lower()
    return any(low == label.lower() or key in low for key, label in PROCESSES.items())


def detect(query: str, units: dict | None = None) -> Clarification:
    """Identify vague approval-limit or dangling-pronoun queries before retrieval."""
    low = query.lower()
    named = [p for p in PROCESSES if p in low]
    for rx, why in VAGUE:
        if re.search(rx, low) and not named:
            return Clarification(
                True,
                why,
                "Which process do you mean? Approval limits differ by process and role.",
                available_options(units),
            )
    return Clarification(False)
