"""interaction/scope.py - infer which departments and topics a question targets."""

import re
from aegisiq.ingestion.normalizer import infer_topic

DEPT_ALIASES = {
    "HR": ["hr", "human resources"],
    "Finance": ["finance", "financial"],
    "Legal": ["legal"],
    "Engineering": ["engineering"],
    "Sales": ["sales"],
    "IT": ["it", "information technology"],
    "Security": ["security"],
    "Procurement": ["procurement"],
    "Operations": ["operations"],
    "Marketing": ["marketing"],
}


def target_departments(query: str) -> set[str]:
    """Extract department names explicitly referenced in the query."""
    low = query.lower()
    return {
        dept
        for dept, aliases in DEPT_ALIASES.items()
        if any(re.search(rf"\b{re.escape(alias)}\b", low) for alias in aliases)
    }


def target_topic(query: str) -> str:
    """Infer topic from the query text using ingestion keywords plus natural query aliases."""
    topic = infer_topic(query)
    if topic != "General":
        return topic
    if re.search(r"\bleave\b", query, re.I):
        return "Leave & Attendance"
    return "General"


def relevant_units(query: str, units: dict) -> list:
    """Return units targeted by the question, regardless of user authorization."""
    depts, topic = target_departments(query), target_topic(query)
    if depts and topic != "General":
        exact = [u for u in units.values() if u.department in depts and u.topic == topic]
        if exact:
            return exact
    return [
        u
        for u in units.values()
        if (depts and u.department in depts) or (topic != "General" and u.topic == topic)
    ]
