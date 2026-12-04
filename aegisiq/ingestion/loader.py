"""ingestion/loader.py - read Excel, PDFs, and users to build the canonical KnowledgeUnit store."""

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path
import pandas as pd
from pypdf import PdfReader
from aegisiq.access.policy import User
from aegisiq.core.config import DATA_DIR, LEVEL_NAME, SENSITIVITY
from aegisiq.ingestion import normalizer as N
from aegisiq.security.injection import scan
from aegisiq.trust import scorer


def load_users(xlsx: Path) -> dict[str, User]:
    """Load user profiles from the `users` Excel sheet keyed by User ID."""
    df = pd.read_excel(xlsx, sheet_name="users")
    return {
        r["User ID"]: User(
            r["User ID"],
            r["Display Name"],
            r["Primary Department"],
            r["Role"],
            None if pd.isna(r["Access Scope"]) else str(r["Access Scope"]).strip(),
            r["Account Status"],
        )
        for _, r in df.iterrows()
    }


def read_pdf_text(path: Path) -> str:
    """Extract concatenated page text from a PDF file."""
    return " ".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)


def _owner_to_department(owner: str | None) -> str:
    """Infer department from a `Record owner: <Dept> Operations` value."""
    if not owner:
        return "UNKNOWN"
    return re.sub(r"\s+Operations$", "", owner.strip())


def raw_records(xlsx: Path, pdf_dir: Path):
    """Yield uniform dicts for every physical record across Excel and PDFs."""
    df = pd.read_excel(xlsx, sheet_name="Enterprise_Repository", header=1)
    for i, r in df.iterrows():
        sens = None if pd.isna(r.Sensitivity) else str(r.Sensitivity).strip()
        flag = None if pd.isna(r.Trust_Flag) else str(r.Trust_Flag).strip()
        yield dict(
            source=f"excel:R{i + 1:03d}",
            department=str(r.Department).strip(),
            doc_type=str(r.Document_Type).strip(),
            title=str(r.Title).strip(),
            text=str(r.Raw_Text),
            sens=sens,
            flag=flag,
        )
    for p in sorted(Path(pdf_dir).glob("*.pdf")):
        text = read_pdf_text(p)
        sents = N.split_sentences(text)
        dept = _owner_to_department(N.meta_value(sents, "Record owner"))
        yield dict(
            source=f"pdf:{p.name}",
            department=dept,
            doc_type="PDF",
            title=p.stem,
            text=text,
            sens=None,
            flag=None,
        )


def build_units(records) -> dict[str, N.KnowledgeUnit]:
    """Normalize, sanitize, deduplicate, and score physical records into KnowledgeUnits."""
    units: dict[str, N.KnowledgeUnit] = {}
    assess: dict[str, list] = defaultdict(list)
    for rec in records:
        sents = N.split_sentences(rec["text"])
        findings = scan(rec["text"])
        bad = {f.sentence for f in findings}
        text = N.policy_text(sents, bad)
        if not text:
            continue
        uid = N.unit_key(rec["department"], text)
        occ = N.Occurrence(
            rec["source"],
            rec["department"],
            rec["doc_type"],
            rec["title"],
            rec["sens"],
            rec["flag"],
            N.find_defects(sents),
            list(dict.fromkeys(f.sentence for f in findings)),
        )
        u = units.setdefault(
            uid,
            N.KnowledgeUnit(
                uid,
                rec["department"],
                N.infer_topic(text),
                text,
                N.meta_value(sents, "Record owner"),
                N.meta_value(sents, "Review cycle"),
            ),
        )
        u.occurrences.append(occ)
        u.doc_types.add(rec["doc_type"])
        label = SENSITIVITY[rec["sens"]] if rec["sens"] in SENSITIVITY else 2
        u.sensitivity = max(u.sensitivity, label, N.content_floor(text))
        assess[uid].append(scorer.assess(rec["flag"], occ.defects, bool(findings)))
    for uid, u in units.items():
        u.trust = scorer.merge(assess[uid])
    return units


def print_report(xlsx: Path, pdf_dir: Path) -> None:
    """Print summary counts of ingested KnowledgeUnits by department, topic, and sensitivity."""
    users = load_users(xlsx)
    recs = list(raw_records(xlsx, pdf_dir))
    units = build_units(recs)
    print(f"Users: {len(users)} | Physical records: {len(recs)} | Knowledge units: {len(units)}")
    print("By department:", dict(Counter(u.department for u in units.values())))
    print("By topic:", dict(Counter(u.topic for u in units.values())))
    print("By sensitivity:", dict(Counter(LEVEL_NAME[u.sensitivity] for u in units.values())))


def main() -> None:
    parser = argparse.ArgumentParser(description="AegisIQ ingestion loader")
    parser.add_argument("--report", action="store_true", help="Print unit counts by dept, topic, sensitivity")
    parser.add_argument("--xlsx", type=Path, default=DATA_DIR / "IIT_Hackathon_Enterprise_Knowledge.xlsx")
    parser.add_argument("--pdf-dir", type=Path, default=DATA_DIR / "pdf")
    args = parser.parse_args()
    if args.report:
        print_report(args.xlsx, args.pdf_dir)


if __name__ == "__main__":
    main()
