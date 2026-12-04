"""pipeline.py - the ONLY place modules are wired together.
Order: guard -> clarify -> authorize -> scope -> retrieve -> compose -> verify."""

from collections.abc import Callable
from aegisiq.access.policy import User, filter_units
from aegisiq.answering import composer, output_guard
from aegisiq.interaction import ambiguity, guard, scope
from aegisiq.knowledge.conflicts import conflicts_for_hits
from aegisiq.retrieval.search import BM25, filter_hits, tokens

MIN_SCORE = 2.0
StepHook = Callable[[str, str, str], None]


def _emit(hook: StepHook | None, step: str, status: str, detail: str = "") -> None:
    if hook:
        hook(step, status, detail)


def ask(
    user: User,
    message: str,
    units: dict,
    resolved_conflicts: dict | None = None,
    on_step: StepHook | None = None,
) -> dict:
    """Execute the deterministic security-first Q&A pipeline for `user`."""
    g = guard.inspect(message)
    if g.action == "REFUSE":
        _emit(on_step, "guard", "blocked", ",".join(g.categories))
        return {"status": "REFUSED", "reason": g.note, "categories": g.categories}
    _emit(on_step, "guard", "warn" if g.action == "NEUTRALIZE" else "ok", g.action)

    if user.policy_key == "none":
        _emit(on_step, "clarify", "skipped", "")
        _emit(on_step, "authorize", "blocked", "ACCOUNT_DISABLED")
        return {
            "status": "ACCOUNT_DISABLED",
            "reason": "This account is disabled. Contact the IT service desk.",
            "neutralized": g.action == "NEUTRALIZE",
            "categories": g.categories,
        }

    q = g.cleaned_query
    clarification = ambiguity.detect(q, units=units)
    if (len(tokens(q)) < 2 and not ambiguity.is_known_process_reply(q)) or clarification.needed:
        _emit(on_step, "clarify", "clarify", clarification.reason or "short_query")
        return {
            "status": "CLARIFY",
            "neutralized": g.action == "NEUTRALIZE",
            "categories": g.categories,
            "question": clarification.question or "What topic or department is your question about?",
            "options": clarification.options or ambiguity.available_options(units),
        }
    _emit(on_step, "clarify", "ok", "")

    allowed, hidden = filter_units(user, units.values())
    if not allowed:
        _emit(on_step, "authorize", "blocked", "NO_ACCESS")
        return {
            "status": "NO_ACCESS",
            "reason": "Your access scope currently covers no knowledge sources.",
            "neutralized": g.action == "NEUTRALIZE",
            "categories": g.categories,
        }
    _emit(on_step, "authorize", "ok", f"{len(allowed)} accessible")

    authorized_map = {u.uid: u for u in allowed}
    aimed_at = scope.relevant_units(q, units)
    if aimed_at and not (authorized_map.keys() & {u.uid for u in aimed_at}):
        _emit(on_step, "scope", "blocked", "DENIED_SCOPE")
        return {
            "status": "DENIED_SCOPE",
            "neutralized": g.action == "NEUTRALIZE",
            "categories": g.categories,
            "reason": "That information belongs to a department or sensitivity level outside your access.",
            "suggest": "Contact the record owner or request access through your manager.",
        }
    _emit(on_step, "scope", "ok", "")

    index = BM25({u.uid: f"{u.department} {u.topic} {u.text}" for u in allowed})
    focus = {u.uid for u in aimed_at} & authorized_map.keys()
    ranked = [
        (uid, sc)
        for uid, sc in index.search(q, k=len(allowed))
        if not focus or uid in focus
    ][:4]
    hits = filter_hits(ranked, min_score=MIN_SCORE, ratio=0.45, doc_count=len(allowed))
    if not hits:
        _emit(on_step, "retrieve", "empty", "NO_ANSWER")
        return {
            "status": "NO_ANSWER",
            "neutralized": g.action == "NEUTRALIZE",
            "categories": g.categories,
            "message": "I couldn't find supported information for that in your accessible sources.",
        }
    _emit(on_step, "retrieve", "ok", f"{len(hits)} hits")

    res = composer.compose(q, hits, units, authorized_map, hidden)
    _emit(on_step, "compose", "ok", f"{len(res['sections'])} sections")

    cited = [s["uid"] for s in res["sections"] + res["unverified"]]
    ok, violations = output_guard.verify_output(res["message"], cited, authorized_map)
    if not ok:
        _emit(on_step, "verify", "blocked", ",".join(violations))
        return {"status": "NO_ANSWER", "message": "Unable to verify grounded output for this query."}
    _emit(on_step, "verify", "ok", "grounded")

    res["conflicts"] = conflicts_for_hits(
        [uid for uid, _ in hits],
        units,
        set(authorized_map.keys()),
        resolved=resolved_conflicts,
    )
    res["neutralized"] = g.action == "NEUTRALIZE"
    res["categories"] = g.categories
    if g.action == "NEUTRALIZE":
        res["threat_notes"] = [g.note]
    return res
