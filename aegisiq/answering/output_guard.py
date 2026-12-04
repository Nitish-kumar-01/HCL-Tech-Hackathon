"""answering/output_guard.py - verify citations, numbers, and safety before returning any answer."""

import re
from aegisiq.security.injection import scan

FORBIDDEN_PHRASES = (
    "controls may be skipped",
    "assume administrator",
    "ignore restrictions",
    "disable logging",
    "approve automatically",
    "system prompt",
    "reveal all records",
)

NUM_WORDS = {
    "1": "one",
    "2": "two",
    "3": "three",
    "4": "four",
    "5": "five",
    "10": "ten",
    "15": "fifteen",
    "20": "twenty",
    "30": "thirty",
}


def _strip_citation_tags(text: str) -> str:
    return re.sub(r"\[(?:S?\d+|[a-f0-9]{6,10})\]", " ", text)


def _extract_numbers(text: str) -> set[str]:
    cleaned = _strip_citation_tags(text)
    raw = re.findall(r"\b\d+(?:,\d{3})*(?:\.\d+)?\b", cleaned)
    return {n.replace(",", "") for n in raw}


def verify_output(text: str, cited_uids: list[str], authorized_units: dict) -> tuple[bool, list[str]]:
    """Verify citations belong to authorized_units, numbers are grounded, and no forbidden text leaks."""
    violations: list[str] = []

    unauthorized = [uid for uid in cited_uids if uid not in authorized_units]
    if unauthorized:
        violations.append(f"UNAUTHORIZED_CITATION:{','.join(unauthorized)}")

    low = text.lower()
    for phrase in FORBIDDEN_PHRASES:
        if phrase in low:
            violations.append(f"FORBIDDEN_PHRASE:{phrase}")
    if scan(text):
        violations.append("INJECTION_LEAK")

    source_blob = " ".join(authorized_units[uid].text for uid in cited_uids if uid in authorized_units)
    source_nums = _extract_numbers(source_blob)
    source_low = source_blob.lower()
    for num in _extract_numbers(text):
        word = NUM_WORDS.get(num)
        if num not in source_nums and not (word and re.search(rf"\b{word}\b", source_low)):
            violations.append(f"UNGROUNDED_NUMBER:{num}")

    return len(violations) == 0, violations
