"""ingestion/uploads.py - live document ingestion reusing the Phase 1-2 pipeline."""

import io
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from pypdf import PdfReader
from aegisiq.core.config import LEVEL_NAME
from aegisiq.core.errors import IngestionError
from aegisiq.ingestion import normalizer as N
from aegisiq.knowledge.conflicts import declared_conflicts, variant_conflicts
from aegisiq.knowledge.store import KnowledgeStore
from aegisiq.security.injection import scan
from aegisiq.trust import scorer

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_EXTS = {".pdf", ".txt", ".docx"}


def _extract_text(filename: str, content: bytes) -> str:
    if len(content) > MAX_UPLOAD_BYTES:
        raise IngestionError("File exceeds 10 MB upload limit.")
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTS:
        raise IngestionError(f"Unsupported file type '{ext}'. Allowed: PDF, TXT, DOCX.")
    if ext == ".txt":
        return content.decode("utf-8", errors="replace")
    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(content))
        return " ".join((page.extract_text() or "") for page in reader.pages)
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    return " ".join(elem.text for elem in root.iter() if elem.tag.endswith("}t") and elem.text)


def ingest_upload(filename: str, content: bytes, store: KnowledgeStore) -> dict:
    """Ingest a newly uploaded PDF/TXT/DOCX through the full security & trust pipeline."""
    t0 = time.perf_counter()
    raw_text = _extract_text(filename, content)
    sents = N.split_sentences(raw_text)
    if not sents:
        raise IngestionError("Uploaded document contains no extractable text.")

    findings = scan(raw_text)
    bad = {f.sentence for f in findings}
    clean_text = N.policy_text(sents, bad)
    if not clean_text:
        raise IngestionError("No policy statements remained after sanitization.")

    defects = N.find_defects(sents)
    owner = N.meta_value(sents, "Record owner")
    dept = re.sub(r"\s+Operations$", "", owner.strip()) if owner else "UNASSIGNED"
    doc_type = filename.rsplit(".", 1)[-1].upper() if "." in filename else "UPLOAD"
    uid = N.unit_key(dept, clean_text)
    topic = N.infer_topic(clean_text)
    sensitivity = max(2, N.content_floor(clean_text))  # unknown -> Confidential

    occ = N.Occurrence(
        source=f"upload:{filename}",
        department=dept,
        doc_type=doc_type,
        title=filename,
        sensitivity_label=None,
        trust_flag=None,
        defects=defects,
        injected_sentences=list(dict.fromkeys(f.sentence for f in findings)),
    )

    existing = store.snapshot_units().get(uid)
    deduped = existing is not None
    if existing:
        existing.occurrences.append(occ)
        existing.doc_types.add(doc_type)
        existing.sensitivity = max(existing.sensitivity, sensitivity)
        unit = existing
    else:
        unit = N.KnowledgeUnit(
            uid=uid,
            department=dept,
            topic=topic,
            text=clean_text,
            owner=owner,
            review_cycle=N.meta_value(sents, "Review cycle"),
            occurrences=[occ],
            sensitivity=sensitivity,
            doc_types={doc_type},
        )

    assessments = [
        scorer.assess(o.trust_flag, o.defects, bool(o.injected_sentences))
        for o in unit.occurrences
    ]
    unit.trust = scorer.merge(assessments)
    store.upsert_unit(unit)

    snapshot = store.snapshot_units()
    rel_conflicts = [
        c for c in variant_conflicts(snapshot) if uid in {c["a"], c["b"]}
    ] + [c for c in declared_conflicts(snapshot) if c["uid"] == uid]

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "uid": uid,
        "department": dept,
        "topic": topic,
        "sensitivity": LEVEL_NAME[unit.sensitivity],
        "trust_tier": unit.trust.tier,
        "duration_ms": elapsed_ms,
        "steps": {
            "extracted": {"sentences": len(sents), "chars": len(raw_text)},
            "scanned": {"threats_removed": len(findings), "categories": sorted({f.category for f in findings})},
            "defects": {"codes": defects},
            "deduped": {"merged_with_existing": deduped, "uid": uid},
            "classified": {"department": dept, "topic": topic, "sensitivity": LEVEL_NAME[unit.sensitivity]},
            "conflicts": {"count": len(rel_conflicts), "items": rel_conflicts},
            "indexed": {"total_units": len(snapshot), "duration_ms": elapsed_ms},
        },
    }
