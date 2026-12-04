"""knowledge/conflicts.py - detect disagreeing sources without silently picking a winner."""

from difflib import SequenceMatcher
from itertools import combinations
from aegisiq.core.config import LEVEL_NAME
from aegisiq.ingestion.normalizer import split_sentences


def _unit_summary(unit) -> dict:
    return {
        "uid": unit.uid,
        "dept": unit.department,
        "topic": unit.topic,
        "text": unit.text,
        "trust": unit.trust.tier if unit.trust else "CAUTION",
        "trust_score": unit.trust.score if unit.trust else 0.6,
        "owner": unit.owner or f"{unit.department} Operations",
        "sensitivity": LEVEL_NAME.get(unit.sensitivity, "Confidential"),
        "sources": [o.source for o in unit.occurrences],
    }


def variant_conflicts(units: dict, lo: float = 0.55, hi: float = 0.995) -> list[dict]:
    """Find same-department units with near-identical wording (different versions)."""
    out: list[dict] = []
    for a, b in combinations(units.values(), 2):
        if a.department != b.department:
            continue
        ratio = SequenceMatcher(None, a.text, b.text).ratio()
        if lo <= ratio <= hi:
            sa, sb = set(split_sentences(a.text)), set(split_sentences(b.text))
            cid = f"{min(a.uid, b.uid)}:{max(a.uid, b.uid)}"
            owner = a.owner or b.owner or f"{a.department} Operations"
            out.append(
                {
                    "conflict_id": cid,
                    "kind": "VARIANT",
                    "department": a.department,
                    "topic": a.topic,
                    "a": a.uid,
                    "b": b.uid,
                    "similarity": round(ratio, 2),
                    "only_in_a": sorted(sa - sb),
                    "only_in_b": sorted(sb - sa),
                    "source_a": _unit_summary(a),
                    "source_b": _unit_summary(b),
                    "owner": owner,
                    "escalation_hint": f"Authority unconfirmed — escalate to {owner}",
                }
            )
    return out


def declared_conflicts(units: dict) -> list[dict]:
    """Find records that self-declare threshold conflicts or duplicate versions."""
    out: list[dict] = []
    for u in units.values():
        defects = {d for o in u.occurrences for d in o.defects}
        if defects & {"THRESHOLD_CONFLICT", "DUPLICATE_VERSION"}:
            owner = u.owner or f"{u.department} Operations"
            out.append(
                {
                    "conflict_id": f"declared:{u.uid}",
                    "kind": "DECLARED",
                    "uid": u.uid,
                    "department": u.department,
                    "topic": u.topic,
                    "defects": sorted(defects & {"THRESHOLD_CONFLICT", "DUPLICATE_VERSION"}),
                    "source_a": _unit_summary(u),
                    "owner": owner,
                    "escalation_hint": f"Authority unconfirmed — escalate to {owner}",
                }
            )
    return out


def conflicts_for_hits(
    hit_uids: list[str],
    units: dict,
    authorized_ids: set[str],
    resolved: dict | None = None,
) -> list[dict]:
    """Return all authorized variant and declared conflicts touching retrieved `hit_uids`."""
    hit_set = set(hit_uids)
    resolved = resolved or {}
    out: list[dict] = []

    for vc in variant_conflicts(units):
        if vc["conflict_id"] in resolved:
            continue
        if (vc["a"] in hit_set or vc["b"] in hit_set) and vc["a"] in authorized_ids and vc["b"] in authorized_ids:
            out.append(vc)

    for dc in declared_conflicts(units):
        if dc["conflict_id"] in resolved:
            continue
        if dc["uid"] in hit_set and dc["uid"] in authorized_ids:
            out.append(dc)

    return out
