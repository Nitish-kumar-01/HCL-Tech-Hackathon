"""answering/composer.py - build tier-aware, department-grouped, cited answers."""

from aegisiq.answering import llm, output_guard
from aegisiq.core.config import LEVEL_NAME
from aegisiq.core.logging import get_logger

logger = get_logger("aegisiq.composer")

MODE_BY_TIER = {
    "VERIFIED": "STATE",
    "CAUTION": "STATE_WITH_CAVEAT",
    "LOW": "UNVERIFIED_ONLY",
}


def _build_section(unit, score: float, index: int) -> dict:
    tier = unit.trust.tier if unit.trust else "CAUTION"
    reasons = list(unit.trust.reasons) if unit.trust else []
    return {
        "citation": f"[{index}]",
        "uid": unit.uid,
        "dept": unit.department,
        "topic": unit.topic,
        "text": unit.text,
        "trust": tier,
        "trust_score": unit.trust.score if unit.trust else 0.6,
        "mode": MODE_BY_TIER.get(tier, "STATE_WITH_CAVEAT"),
        "caveats": reasons,
        "owner": unit.owner,
        "review_cycle": unit.review_cycle,
        "sensitivity": LEVEL_NAME.get(unit.sensitivity, "Confidential"),
        "occurrences": [
            {"source": o.source, "doc_type": o.doc_type, "title": o.title, "defects": o.defects}
            for o in unit.occurrences
        ],
        "score": score,
    }


def _missing_limit_note(question: str, sections: list[dict]) -> str | None:
    low = question.lower()
    if not any(k in low for k in ("limit", "variance", "authority", "threshold")):
        return None
    combined = " ".join(s["text"].lower() for s in sections)
    if any(k in combined for k in ("account manager", "regional sales manager", "role-specific")):
        return None
    owners = ", ".join(sorted({s["owner"] or f"{s['dept']} Operations" for s in sections})) or "the record owner"
    return f"Note: Role-specific approval limits are not documented in these records; confirm with {owners}."


def _extractive_message(question: str, sections: list[dict], unverified: list[dict]) -> str:
    parts: list[str] = []
    by_dept: dict[str, list[dict]] = {}
    for sec in sections:
        by_dept.setdefault(sec["dept"], []).append(sec)
    for dept, items in by_dept.items():
        lines = [f"{dept}:"]
        for s in items:
            prefix = "[Caution] " if s["mode"] == "STATE_WITH_CAVEAT" else ""
            lines.append(f"- {prefix}{s['text']} {s['citation']}")
        parts.append("\n".join(lines))
    note = _missing_limit_note(question, sections)
    if note:
        parts.append(note)
    if unverified:
        owners = ", ".join(sorted({u["owner"] or f"{u['dept']} Operations" for u in unverified}))
        parts.append(f"Unverified information (not stated as policy — confirm with {owners}):")
        for u in unverified:
            parts.append(f"- {u['text']} {u['citation']}")
    return "\n\n".join(parts)


def compose(question: str, hits: list[tuple[str, float]], units: dict, authorized_units: dict, hidden_count: int) -> dict:
    """Compose a grounded, department-grouped answer verified by output_guard."""
    sections: list[dict] = []
    unverified: list[dict] = []
    for idx, (uid, score) in enumerate(hits, start=1):
        sec = _build_section(units[uid], score, idx)
        if sec["mode"] == "UNVERIFIED_ONLY":
            unverified.append(sec)
        else:
            sections.append(sec)

    extractive = _extractive_message(question, sections, unverified)
    llm_text = llm.generate(sections, question)
    message = extractive
    if llm_text:
        ok, violations = output_guard.verify_output(llm_text, [s["uid"] for s in sections], authorized_units)
        if ok:
            message = llm_text
        else:
            logger.warning("Output guard blocked LLM output; using extractive fallback", extra={"violations": violations})

    return {
        "status": "ANSWERED",
        "message": message,
        "sections": sections,
        "unverified": unverified,
        "departments": sorted({s["dept"] for s in sections + unverified}),
        "more_restricted_sources": hidden_count > 0,
    }
