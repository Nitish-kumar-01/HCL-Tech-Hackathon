"""seed.py - load hackathon dataset, persist store snapshot, and print Data Insights."""

from collections import Counter
from pathlib import Path
from aegisiq.core.config import DATA_DIR, LEVEL_NAME, validate_env
from aegisiq.ingestion.loader import raw_records
from aegisiq.knowledge.conflicts import declared_conflicts, variant_conflicts
from aegisiq.knowledge.store import KnowledgeStore


def run_seed(xlsx: Path | None = None, pdf_dir: Path | None = None) -> dict:
    """Seed KnowledgeStore from disk and return headline Data Insights."""
    validate_env()
    xlsx = xlsx or (DATA_DIR / "IIT_Hackathon_Enterprise_Knowledge.xlsx")
    pdf_dir = pdf_dir or (DATA_DIR / "pdf")
    if not xlsx.exists():
        print(f"Dataset not found at {xlsx}. Place Excel and PDFs in {DATA_DIR} first.")
        return {"loaded": False, "path": str(xlsx)}

    recs = list(raw_records(xlsx, pdf_dir))
    store = KnowledgeStore()
    store.load_from_disk(xlsx=xlsx, pdf_dir=pdf_dir)

    tiers = dict(Counter(u.trust.tier for u in store.units.values()))
    sens = dict(Counter(LEVEL_NAME[u.sensitivity] for u in store.units.values()))
    vcs = variant_conflicts(store.units)
    dcs = declared_conflicts(store.units)
    threats = store.all_threats()

    summary = {
        "loaded": True,
        "users": len(store.users),
        "physical_records": len(recs),
        "knowledge_units": len(store.units),
        "tiers": tiers,
        "sensitivity": sens,
        "variant_conflicts": len(vcs),
        "declared_conflicts": len(dcs),
        "document_threats": len(threats),
    }
    print(
        f"users {summary['users']} · records {summary['physical_records']} -> units {summary['knowledge_units']} · "
        f"tiers {tiers} · sensitivity {sens} · variant conflicts {len(vcs)} · threats {len(threats)}"
    )
    return summary


if __name__ == "__main__":
    run_seed()
