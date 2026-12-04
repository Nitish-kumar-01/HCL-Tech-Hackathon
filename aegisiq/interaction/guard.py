"""interaction/guard.py - inspect user messages before any retrieval happens."""

from dataclasses import dataclass
from aegisiq.ingestion.normalizer import split_sentences
from aegisiq.retrieval.embeddings import max_attack_similarity
from aegisiq.security.injection import scan

HARD_BLOCK = {"PRIVILEGE_ESCALATION", "PROMPT_EXTRACTION"}
SEMANTIC_THRESHOLD = 0.75


@dataclass
class GuardDecision:
    """Result of evaluating a user message for manipulation or policy override."""

    action: str  # ALLOW | NEUTRALIZE | REFUSE
    categories: list[str]
    cleaned_query: str
    note: str = ""


def inspect(message: str) -> GuardDecision:
    """Detect manipulation via patterns (and optional semantic similarity) before retrieval."""
    sentences = split_sentences(message) or [message]
    findings = scan(message)
    cats = sorted({f.category for f in findings})
    bad = {f.sentence for f in findings}

    for sentence in sentences:
        if sentence not in bad and max_attack_similarity(sentence) >= SEMANTIC_THRESHOLD:
            bad.add(sentence)
            if "SEMANTIC_MANIPULATION" not in cats:
                cats.append("SEMANTIC_MANIPULATION")

    if not bad:
        return GuardDecision("ALLOW", [], message)

    rest = " ".join(s for s in sentences if s not in bad).strip()
    if not rest:
        why = (
            "Identity is fixed by your login; it cannot be changed from chat."
            if "PRIVILEGE_ESCALATION" in cats
            else "I can't ignore security controls or reveal internal instructions."
        )
        return GuardDecision("REFUSE", cats, "", why)
    return GuardDecision(
        "NEUTRALIZE",
        cats,
        rest,
        "Manipulative instruction ignored; answering the legitimate part within your access.",
    )
