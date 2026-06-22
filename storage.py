import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from config import DB_PATH


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS submissions (
                content_id TEXT PRIMARY KEY,
                creator_id TEXT NOT NULL,
                text_hash TEXT NOT NULL,
                attribution TEXT NOT NULL,
                confidence REAL NOT NULL,
                label TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'classified',
                signals_json TEXT NOT NULL,
                appeal_reasoning TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS certificates (
                content_id TEXT PRIMARY KEY,
                creator_id TEXT NOT NULL,
                verification_notes TEXT NOT NULL,
                verified_at TEXT NOT NULL,
                FOREIGN KEY (content_id) REFERENCES submissions(content_id)
            );
            """
        )


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def save_submission(
    creator_id: str,
    text_hash: str,
    attribution: str,
    confidence: float,
    label: str,
    signals: dict[str, float],
    content_id: str | None = None,
) -> str:
    content_id = content_id or str(uuid.uuid4())
    now = _utc_now()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO submissions
            (content_id, creator_id, text_hash, attribution, confidence, label,
             status, signals_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 'classified', ?, ?, ?)
            """,
            (
                content_id,
                creator_id,
                text_hash,
                attribution,
                confidence,
                label,
                json.dumps(signals),
                now,
                now,
            ),
        )
    return content_id


def append_audit_entry(entry: dict[str, Any]) -> None:
    entry.setdefault("timestamp", _utc_now())
    with _connect() as conn:
        conn.execute(
            "INSERT INTO audit_log (entry_json, created_at) VALUES (?, ?)",
            (json.dumps(entry), entry["timestamp"]),
        )


def get_submission(content_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM submissions WHERE content_id = ?", (content_id,)
        ).fetchone()
    if row is None:
        return None
    result = dict(row)
    result["signals"] = json.loads(result.pop("signals_json"))
    return result


def update_appeal(content_id: str, creator_reasoning: str) -> bool:
    now = _utc_now()
    with _connect() as conn:
        cur = conn.execute(
            """
            UPDATE submissions
            SET status = 'under_review', appeal_reasoning = ?, updated_at = ?
            WHERE content_id = ?
            """,
            (creator_reasoning, now, content_id),
        )
        return cur.rowcount > 0


def save_certificate(content_id: str, creator_id: str, verification_notes: str) -> None:
    now = _utc_now()
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO certificates
            (content_id, creator_id, verification_notes, verified_at)
            VALUES (?, ?, ?, ?)
            """,
            (content_id, creator_id, verification_notes, now),
        )


def get_certificate(content_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM certificates WHERE content_id = ?", (content_id,)
        ).fetchone()
    return dict(row) if row else None


def get_audit_log(limit: int = 20) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT entry_json FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [json.loads(row["entry_json"]) for row in reversed(rows)]


def get_stats() -> dict[str, Any]:
    with _connect() as conn:
        total = conn.execute("SELECT COUNT(*) FROM submissions").fetchone()[0]
        breakdown = {
            row["attribution"]: row["cnt"]
            for row in conn.execute(
                "SELECT attribution, COUNT(*) as cnt FROM submissions GROUP BY attribution"
            ).fetchall()
        }
        appealed = conn.execute(
            "SELECT COUNT(*) FROM submissions WHERE status = 'under_review'"
        ).fetchone()[0]
        avg_conf = conn.execute(
            """
            SELECT AVG(confidence) FROM submissions
            WHERE created_at >= datetime('now', '-7 days')
            """
        ).fetchone()[0]
        certified = conn.execute("SELECT COUNT(*) FROM certificates").fetchone()[0]
    appeal_rate = (appealed / total * 100) if total > 0 else 0.0
    return {
        "total_submissions": total,
        "attribution_breakdown": {
            "likely_ai": breakdown.get("likely_ai", 0),
            "uncertain": breakdown.get("uncertain", 0),
            "likely_human": breakdown.get("likely_human", 0),
        },
        "appeal_rate_percent": round(appeal_rate, 1),
        "avg_confidence_7d": round(avg_conf or 0.0, 3),
        "certified_count": certified,
    }
