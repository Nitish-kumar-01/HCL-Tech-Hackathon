"""audit/logger.py - durable SQLite audit log storing hashed messages and access decisions."""

import hashlib
import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from aegisiq.core.config import AUDIT_DB_PATH


class AuditLogger:
    """Thread-safe SQLite audit log for chat decisions and admin actions."""

    def __init__(self, db_path: Path = AUDIT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    request_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    department TEXT,
                    message_hash TEXT NOT NULL,
                    message_preview TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    reason_code TEXT NOT NULL,
                    cited_uids TEXT NOT NULL,
                    categories TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    message_hash TEXT NOT NULL,
                    helpful INTEGER NOT NULL
                )
                """
            )

    def log_chat(self, user, message: str, result: dict, request_id: str | None = None) -> str:
        """Persist a chat pipeline decision (never stores secrets or full raw message beyond 80 chars)."""
        req_id = request_id or uuid.uuid4().hex[:12]
        msg_hash = hashlib.sha256(message.encode("utf-8")).hexdigest()[:16]
        preview = " ".join(message.split())[:80]
        cited = [s["uid"] for s in result.get("sections", []) + result.get("unverified", [])]
        cats = list(result.get("categories", []))
        reason = result.get("status", "UNKNOWN")
        if result.get("neutralized"):
            reason = f"{reason}:NEUTRALIZED"
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_events
                (timestamp, request_id, user_id, department, message_hash, message_preview, decision, reason_code, cited_uids, categories)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    req_id,
                    user.user_id,
                    user.department,
                    msg_hash,
                    preview,
                    result.get("status", "UNKNOWN"),
                    reason,
                    json.dumps(cited),
                    json.dumps(cats),
                ),
            )
        return req_id

    def log_admin(self, actor, action: str, target: str, detail: str = "") -> None:
        """Persist an administrative action (stewardship, conflict resolution, upload)."""
        msg_hash = hashlib.sha256(f"{action}:{target}".encode("utf-8")).hexdigest()[:16]
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_events
                (timestamp, request_id, user_id, department, message_hash, message_preview, decision, reason_code, cited_uids, categories)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    uuid.uuid4().hex[:12],
                    actor.user_id,
                    actor.department,
                    msg_hash,
                    detail[:80],
                    action,
                    "ADMIN_ACTION",
                    json.dumps([target]),
                    json.dumps([]),
                ),
            )

    def record_feedback(self, user_id: str, message: str, helpful: bool) -> None:
        msg_hash = hashlib.sha256(message.encode("utf-8")).hexdigest()[:16]
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO feedback (timestamp, user_id, message_hash, helpful) VALUES (?, ?, ?, ?)",
                (datetime.now(timezone.utc).isoformat(), user_id, msg_hash, 1 if helpful else 0),
            )

    def query(self, user_id: str | None = None, decision: str | None = None, limit: int = 50, offset: int = 0) -> dict:
        """Return paginated audit log events filtered optionally by user_id and decision."""
        clauses, params = [], []
        if user_id:
            clauses.append("user_id = ?")
            params.append(user_id)
        if decision:
            clauses.append("decision = ?")
            params.append(decision)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock, self._connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM audit_events {where}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM audit_events {where} ORDER BY id DESC LIMIT ? OFFSET ?",
                [*params, limit, offset],
            ).fetchall()
        items = []
        for r in rows:
            item = dict(r)
            item["cited_uids"] = json.loads(item["cited_uids"])
            item["categories"] = json.loads(item["categories"])
            items.append(item)
        return {"total": total, "items": items}
