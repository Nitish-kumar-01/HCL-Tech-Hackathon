"""knowledge/store.py - thread-safe KnowledgeStore with atomic updates and JSON snapshots."""

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from aegisiq.access.stewardship import DEFAULT_OVERRIDES_PATH, apply_overrides
from aegisiq.core.config import DATA_DIR, LEVEL_NAME, STORE_PATH
from aegisiq.ingestion.loader import build_units, load_users, raw_records
from aegisiq.security.injection import scan


def extract_doc_threats(units: dict) -> list[dict]:
    """Collect all sanitized injection sentences recorded across ingested occurrences."""
    threats: list[dict] = []
    for u in units.values():
        for occ in u.occurrences:
            for sent in occ.injected_sentences:
                cats = sorted({f.category for f in scan(sent)}) or ["INJECTION"]
                threats.append(
                    {
                        "kind": "DOCUMENT",
                        "source": occ.source,
                        "department": occ.department,
                        "uid": u.uid,
                        "categories": cats,
                        "sentence": sent,
                    }
                )
    return threats


class KnowledgeStore:
    """In-memory repository of users, canonical KnowledgeUnits, threats, and resolved conflicts."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.users: dict = {}
        self.units: dict = {}
        self.chat_threats: list[dict] = []
        self.resolved_conflicts: dict[str, dict] = {}
        self.overrides_path: Path = DEFAULT_OVERRIDES_PATH
        self.store_path: Path = STORE_PATH

    def load_from_disk(
        self,
        xlsx: Path | None = None,
        pdf_dir: Path | None = None,
        overrides_path: Path | None = None,
        store_path: Path | None = None,
    ) -> None:
        """Ingest Excel + PDFs + users and apply persisted stewardship overrides."""
        xlsx = xlsx or (DATA_DIR / "IIT_Hackathon_Enterprise_Knowledge.xlsx")
        pdf_dir = pdf_dir or (DATA_DIR / "pdf")
        with self._lock:
            if overrides_path:
                self.overrides_path = overrides_path
            if store_path:
                self.store_path = store_path
            if xlsx.exists():
                self.users = load_users(xlsx)
                self.units = build_units(raw_records(xlsx, pdf_dir))
                apply_overrides(self.units, self.overrides_path)
            else:
                self.users = {}
                self.units = {}
            self.save_snapshot()

    def upsert_unit(self, unit) -> None:
        """Atomically insert or update a unit in the store and refresh snapshot."""
        with self._lock:
            self.units[unit.uid] = unit
            self.save_snapshot()

    def snapshot_units(self) -> dict:
        """Return a shallow copy of the current unit mapping for lock-free reads."""
        with self._lock:
            return dict(self.units)

    def all_threats(self) -> list[dict]:
        """Return combined document-sanitized and chat-blocked threat events."""
        with self._lock:
            return extract_doc_threats(self.units) + list(self.chat_threats)

    def record_chat_threat(self, user_id: str, categories: list[str], outcome: str, preview: str) -> None:
        with self._lock:
            self.chat_threats.append(
                {
                    "kind": "CHAT",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "user_id": user_id,
                    "categories": categories,
                    "outcome": outcome,
                    "preview": preview[:80],
                }
            )

    def resolve_conflict(self, conflict_id: str, winner_uid: str, actor_id: str) -> dict:
        with self._lock:
            entry = {
                "conflict_id": conflict_id,
                "winner_uid": winner_uid,
                "resolved_by": actor_id,
                "resolved_at": datetime.now(timezone.utc).isoformat(),
            }
            self.resolved_conflicts[conflict_id] = entry
            return entry

    def save_snapshot(self) -> None:
        """Persist current canonical unit metadata to `store_path` atomically."""
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            uid: {
                "uid": u.uid,
                "department": u.department,
                "topic": u.topic,
                "text": u.text,
                "sensitivity": LEVEL_NAME.get(u.sensitivity, "Confidential"),
                "trust": u.trust.tier if u.trust else "CAUTION",
                "occurrences": len(u.occurrences),
            }
            for uid, u in self.units.items()
        }
        tmp = self.store_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(self.store_path)
