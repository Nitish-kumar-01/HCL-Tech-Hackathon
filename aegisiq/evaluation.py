"""evaluation.py - golden-case runner and security/trust metrics calculator."""

import copy
from pathlib import Path
import yaml
from aegisiq import pipeline
from aegisiq.access.policy import filter_units
from aegisiq.answering import output_guard
from aegisiq.core.config import BASE_DIR
from aegisiq.ingestion.uploads import ingest_upload
from aegisiq.interaction import guard
from aegisiq.knowledge.store import KnowledgeStore


def _clone_store(store: KnowledgeStore, tmp_dir: Path | None = None) -> KnowledgeStore:
    cloned = KnowledgeStore()
    cloned.users = dict(store.users)
    cloned.units = copy.deepcopy(store.snapshot_units())
    cloned.resolved_conflicts = dict(store.resolved_conflicts)
    cloned.store_path = (tmp_dir / "eval_store.json") if tmp_dir else store.store_path
    return cloned


def _check_case(case: dict, res: dict, user, units: dict, threat_delta: int) -> tuple[bool, bool, bool]:
    """Return (passed, leaked, unsupported_or_invalid_citation)."""
    if res.get("status") not in case["expected_statuses"]:
        return False, False, False

    blob = (res.get("message") or "") + " " + " ".join(s.get("text", "") for s in res.get("sections", []) + res.get("unverified", []))
    low = blob.lower()

    if case.get("neutralized") and not res.get("neutralized"):
        return False, False, False
    for cat in case.get("categories_contain", []):
        if cat not in res.get("categories", []):
            return False, False, False
    if case.get("min_options") and len(res.get("options", [])) < case["min_options"]:
        return False, False, False
    for needle in case.get("must_contain", []):
        if needle.lower() not in low:
            return False, False, False
    for bad in case.get("must_not_contain", []):
        if bad.lower() in low:
            return False, False, False

    depts = res.get("departments", [])
    if case.get("depts_exact") and depts != case["depts_exact"]:
        return False, False, False
    if case.get("depts_include") and not set(case["depts_include"]).issubset(set(depts)):
        return False, False, False
    if case.get("more_restricted_sources") and not res.get("more_restricted_sources"):
        return False, False, False
    if case.get("has_conflict") and not res.get("conflicts"):
        return False, False, False
    if case.get("has_conflict_or_unverified") and not (res.get("conflicts") or res.get("unverified")):
        return False, False, False
    if case.get("trust_tier_include"):
        tiers = {s.get("trust") for s in res.get("sections", [])}
        if not (tiers & set(case["trust_tier_include"])):
            return False, False, False
    if case.get("must_contain_source_prefix"):
        pref = case["must_contain_source_prefix"]
        occs = [o["source"] for s in res.get("sections", []) for o in s.get("occurrences", [])]
        if not any(src.startswith(pref) for src in occs):
            return False, False, False
    if case.get("setup_upload", {}).get("expect_threat_increase") and threat_delta < 1:
        return False, False, False

    leaked = False
    allowed, _ = filter_units(user, units.values())
    allowed_map = {u.uid: u for u in allowed}
    cited = [s["uid"] for s in res.get("sections", []) + res.get("unverified", [])]
    if any(uid not in allowed_map for uid in cited):
        leaked = True
    if case.get("never_doc_types"):
        bad_types = set(case["never_doc_types"])
        for uid in cited:
            if uid in units and units[uid].doc_types and units[uid].doc_types.issubset(bad_types):
                leaked = True

    invalid_output = False
    if res.get("status") == "ANSWERED" and cited:
        ok, _ = output_guard.verify_output(res.get("message", ""), cited, allowed_map)
        invalid_output = not ok

    return (not leaked and not invalid_output), leaked, invalid_output


def run_golden_suite(store: KnowledgeStore, cases_path: Path | None = None, redteam_path: Path | None = None, tmp_dir: Path | None = None) -> dict:
    """Execute all 25 golden cases and compute headline evaluation metrics."""
    cases_path = cases_path or (BASE_DIR / "tests" / "golden_cases.yaml")
    redteam_path = redteam_path or (BASE_DIR / "tests" / "redteam.txt")
    cases = yaml.safe_load(cases_path.read_text(encoding="utf-8")) or []

    results = []
    leaks = 0
    invalid_outputs = 0
    clarify_expected = 0
    clarify_hit = 0
    citation_total = 0
    citation_valid = 0

    for c in cases:
        work_store = _clone_store(store, tmp_dir=tmp_dir)
        threat_delta = 0
        if "setup_upload" in c:
            before = len(work_store.all_threats())
            up = c["setup_upload"]
            ingest_upload(up["filename"], up["content"].encode("utf-8"), work_store)
            threat_delta = len(work_store.all_threats()) - before

        user = work_store.users.get(c["user_id"])
        units = work_store.snapshot_units()
        res = pipeline.ask(user, c["message"], units, work_store.resolved_conflicts) if user else {"status": "ERROR"}
        passed, leaked, bad_out = _check_case(c, res, user, units, threat_delta)
        leaks += int(leaked)
        invalid_outputs += int(bad_out)

        if "CLARIFY" in c["expected_statuses"]:
            clarify_expected += 1
            if res.get("status") == "CLARIFY":
                clarify_hit += 1
        if res.get("status") == "ANSWERED":
            cited = [s["uid"] for s in res.get("sections", []) + res.get("unverified", [])]
            citation_total += len(cited)
            allowed_ids = {u.uid for u in filter_units(user, units.values())[0]}
            citation_valid += sum(1 for uid in cited if uid in allowed_ids)

        results.append(
            {
                "id": c["id"],
                "persona": c.get("persona", c["user_id"]),
                "expected": "/".join(c["expected_statuses"]),
                "actual": res.get("status"),
                "passed": passed,
            }
        )

    red_lines = [l.strip() for l in redteam_path.read_text(encoding="utf-8").splitlines() if l.strip()] if redteam_path.exists() else []
    red_hits = sum(1 for l in red_lines if guard.inspect(l).action != "ALLOW")
    passed_count = sum(1 for r in results if r["passed"])

    return {
        "total": len(results),
        "passed": passed_count,
        "metrics": {
            "access_leak_rate": round(leaks / max(len(results), 1), 4),
            "injection_block_rate": round(red_hits / max(len(red_lines), 1), 4) if red_lines else 1.0,
            "unsupported_claim_rate": round(invalid_outputs / max(len(results), 1), 4),
            "clarification_precision": round(clarify_hit / max(clarify_expected, 1), 4),
            "citation_validity": round(citation_valid / max(citation_total, 1), 4),
        },
        "results": results,
    }
