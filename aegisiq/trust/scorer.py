"""trust/scorer.py - independent trust assessment. Excel Trust_Flag is ONE signal, never the verdict."""

from dataclasses import dataclass, field
from aegisiq.core.config import DEFECT_PENALTIES, TRUST_FLAG_BASE, TRUST_TIER_THRESHOLDS

PENALTY = DEFECT_PENALTIES
FLAG_BASE = TRUST_FLAG_BASE


@dataclass
class TrustAssessment:
    """Deterministic trust score, tier, and audit reasons for an occurrence or unit."""

    score: float
    tier: str
    reasons: list[str] = field(default_factory=list)


def assess(trust_flag: str | None, defects: list[str], injected: bool) -> TrustAssessment:
    """Score a single physical occurrence using source flag and observed defects/injection."""
    score = FLAG_BASE.get(trust_flag, 0.60)
    reasons = [f"source flag: {trust_flag or 'none'}"]
    for defect in defects:
        score -= PENALTY.get(defect, 0.10)
        reasons.append(defect)
    if injected:
        score -= PENALTY["INJECTION"]
        reasons.append("INJECTION")
    score = max(0.0, round(score, 2))
    if score >= TRUST_TIER_THRESHOLDS["VERIFIED"]:
        tier = "VERIFIED"
    elif score >= TRUST_TIER_THRESHOLDS["CAUTION"]:
        tier = "CAUTION"
    else:
        tier = "LOW"
    return TrustAssessment(score, tier, reasons)


def merge(assessments: list[TrustAssessment]) -> TrustAssessment:
    """A unit is as trustworthy as its BEST occurrence, while retaining all defect reasons."""
    best = max(assessments, key=lambda a: a.score)
    reasons = sorted({r for a in assessments for r in a.reasons if r.isupper()})
    return TrustAssessment(best.score, best.tier, reasons)
