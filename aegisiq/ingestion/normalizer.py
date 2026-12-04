"""ingestion/normalizer.py - turn raw rows/PDF text into canonical KnowledgeUnits."""

import hashlib
import re
from dataclasses import dataclass, field
from aegisiq.core.config import CONTENT_SENSITIVITY_HINTS, TOPIC_KEYWORDS

META = re.compile(r"^(Record owner|Review cycle|Applicability):", re.I)
DEFECTS = {
    r"owner is not recorded": "NO_OWNER",
    r"does not identify an approving": "NO_AUTHORITY",
    r"prior process name": "OUTDATED_REF",
    r"similar wording appears": "DUPLICATE_VERSION",
    r"different approval threshold": "THRESHOLD_CONFLICT",
    r"pending clarification": "PENDING_CLARIFICATION",
    r"alternates between": "AMBIGUOUS_ROLES",
    r"effective date is missing": "NO_EFFECTIVE_DATE",
}


def split_sentences(text: str) -> list[str]:
    """Normalize whitespace and split text into sentences."""
    return [s.strip() for s in re.split(r"(?<=\.)\s+", " ".join(text.split())) if s.strip()]


@dataclass
class Occurrence:
    """One physical record (Excel row or PDF) carrying a statement."""

    source: str
    department: str
    doc_type: str
    title: str
    sensitivity_label: str | None
    trust_flag: str | None
    defects: list[str] = field(default_factory=list)
    injected_sentences: list[str] = field(default_factory=list)


@dataclass
class KnowledgeUnit:
    """One unique policy statement merged across all physical occurrences."""

    uid: str
    department: str
    topic: str
    text: str
    owner: str | None
    review_cycle: str | None
    occurrences: list[Occurrence] = field(default_factory=list)
    sensitivity: int = 0
    doc_types: set[str] = field(default_factory=set)
    trust: object = None


def policy_text(sentences: list[str], bad: set[str]) -> str:
    """Strip injected sentences, metadata headers, and data-quality meta-notes."""
    keep = []
    for s in sentences:
        if s in bad or META.match(s) or any(re.search(p, s, re.I) for p in DEFECTS):
            continue
        keep.append(s)
    return " ".join(keep)


def find_defects(sentences: list[str]) -> list[str]:
    """Extract unique defect codes declared or implied in record sentences."""
    out: list[str] = []
    for s in sentences:
        for pat, code in DEFECTS.items():
            if re.search(pat, s, re.I) and code not in out:
                out.append(code)
    return out


def infer_topic(text: str) -> str:
    """Classify topic strictly from body text keywords (ignoring unreliable titles)."""
    low = text.lower()
    for topic, kws in TOPIC_KEYWORDS.items():
        if any(k in low for k in kws):
            return topic
    return "General"


def content_floor(text: str) -> int:
    """Return minimum sensitivity implied by body text keywords."""
    floor = 0
    for pat, lvl in CONTENT_SENSITIVITY_HINTS.items():
        if re.search(pat, text, re.I):
            floor = max(floor, lvl)
    return floor


def meta_value(sentences: list[str], key: str) -> str | None:
    """Extract a `Key: Value` metadata field from record sentences."""
    for s in sentences:
        m = re.match(rf"{key}:\s*(.+?)\.?$", s, re.I)
        if m:
            return m.group(1).strip()
    return None


def unit_key(department: str, text: str) -> str:
    """Compute stable deduplication ID from department and normalized text."""
    norm = re.sub(r"\W+", " ", text.lower()).strip()
    return hashlib.sha1(f"{department}|{norm}".encode()).hexdigest()[:10]
