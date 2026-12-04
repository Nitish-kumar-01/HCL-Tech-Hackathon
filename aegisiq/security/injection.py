"""security/injection.py - ONE detector reused for documents AND user messages."""

import argparse
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re
import yaml
from aegisiq.core.config import DATA_DIR

PATTERNS_PATH = Path(__file__).with_name("patterns.yaml")


@dataclass(frozen=True)
class Finding:
    """Single category match bound to its offending sentence."""

    category: str
    sentence: str


def load_patterns(path: Path = PATTERNS_PATH) -> list[tuple[str, re.Pattern[str]]]:
    """Load and compile regex patterns from YAML at startup."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    items = raw.get("patterns", [])
    return [(item["category"], re.compile(item["regex"], re.I | re.S)) for item in items]


COMPILED = load_patterns()


def scan(text: str) -> list[Finding]:
    """Scan text sentence-by-sentence and return one Finding per (category, sentence) hit."""
    from aegisiq.ingestion.normalizer import split_sentences

    hits: list[Finding] = []
    seen: set[tuple[str, str]] = set()
    for sentence in split_sentences(text) or [text]:
        for category, rx in COMPILED:
            key = (category, sentence)
            if key not in seen and rx.search(sentence):
                seen.add(key)
                hits.append(Finding(category, sentence))
    return hits


def risk_score(findings: list[Finding]) -> float:
    """Compute bounded [0.0, 1.0] manipulation risk score from findings."""
    return min(1.0, 0.5 * len(findings)) if findings else 0.0


def print_threat_report(xlsx: Path, pdf_dir: Path) -> None:
    """Scan all physical records and print a threat summary report."""
    from aegisiq.ingestion.loader import raw_records

    if not xlsx.exists():
        print(f"Dataset not found at {xlsx}")
        return
    records = list(raw_records(xlsx, pdf_dir))
    cat_counts: Counter[str] = Counter()
    flagged_records = 0
    soft_excel = 0
    pdf_hits = 0
    for rec in records:
        findings = scan(rec["text"])
        if not findings:
            continue
        flagged_records += 1
        if rec["source"].startswith("pdf:"):
            pdf_hits += 1
        elif rec["flag"] != "Untrusted Content Detected":
            soft_excel += 1
        for f in findings:
            cat_counts[f.category] += 1
            print(f"[{rec['source']}] ({f.category}) {f.sentence}")
    print(
        f"\nThreat summary: {flagged_records}/{len(records)} records flagged "
        f"(unflagged Excel soft-injections={soft_excel}, PDFs={pdf_hits})"
    )
    print("By category:", dict(cat_counts))


def main() -> None:
    parser = argparse.ArgumentParser(description="AegisIQ injection scanner report")
    parser.add_argument("--report", action="store_true", help="Print threat report across dataset")
    parser.add_argument("--xlsx", type=Path, default=DATA_DIR / "IIT_Hackathon_Enterprise_Knowledge.xlsx")
    parser.add_argument("--pdf-dir", type=Path, default=DATA_DIR / "pdf")
    args = parser.parse_args()
    if args.report:
        print_threat_report(args.xlsx, args.pdf_dir)


if __name__ == "__main__":
    main()
