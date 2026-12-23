"""SQLite-backed activity log storage (`logs` table)."""

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from shared.config import DB_PATH
from shared.db import ensure_database, get_connection
from shared.models import LogCategory, LogEntry, LogLevel


def _resolve_db_path(file_path: Optional[Path] = None, db_path: Optional[Path] = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    if file_path is not None:
        p = Path(file_path)
        return p.with_suffix(".db") if p.suffix.lower() == ".json" else p
    return Path(DB_PATH)


def _row_to_log(row: sqlite3.Row) -> LogEntry:
    try:
        details = json.loads(row["details"] or "{}")
        if not isinstance(details, dict):
            details = {}
    except json.JSONDecodeError:
        details = {}

    try:
        level = LogLevel(row["level"])
    except ValueError:
        level = LogLevel.INFO

    try:
        category = LogCategory(row["category"])
    except ValueError:
        category = LogCategory.SYSTEM

    return LogEntry(
        id=str(row["id"]),
        timestamp=str(row["timestamp"]),
        user=str(row["user"]),
        level=level,
        category=category,
        action=str(row["action"]),
        message=str(row["message"]),
        post_id=row["post_id"],
        details=details,
    )


class LogStorage:
    """Persists recent application, auth, and Telegram activity logs in SQLite."""

    def __init__(
        self,
        file_path: Optional[Path] = None,
        db_path: Optional[Path] = None,
        max_entries: int = 1000,
    ):
        self.db_path = _resolve_db_path(file_path=file_path, db_path=db_path)
        self.file_path = self.db_path
        self.max_entries = max_entries
        ensure_database(self.db_path)

    def add(
        self,
        action: str,
        message: str,
        user: str = "Web UI",
        level: LogLevel = LogLevel.INFO,
        category: LogCategory = LogCategory.SYSTEM,
        post_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        user_id: Optional[int] = None,
    ) -> LogEntry:
        """Insert a new log entry and trim older entries beyond max_entries."""
        clean_user = (user or "Web UI").strip() or "Web UI"
        entry = LogEntry(
            id=f"log_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}",
            user=clean_user,
            level=level,
            category=category,
            action=action,
            message=message,
            post_id=post_id,
            details=details or {},
        )
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO logs (
                    id, timestamp, user, user_id, level, category,
                    action, message, post_id, details
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.id,
                    entry.timestamp,
                    entry.user,
                    user_id,
                    entry.level.value,
                    entry.category.value,
                    entry.action,
                    entry.message,
                    entry.post_id,
                    json.dumps(entry.details, ensure_ascii=False),
                ),
            )
            conn.execute(
                """
                DELETE FROM logs
                WHERE id NOT IN (
                    SELECT id FROM logs ORDER BY timestamp DESC, rowid DESC LIMIT ?
                )
                """,
                (self.max_entries,),
            )
        return entry

    def get_all(
        self,
        level: Optional[LogLevel] = None,
        category: Optional[LogCategory] = None,
        user: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 200,
    ) -> List[LogEntry]:
        """Return filtered log entries ordered newest first."""
        clauses: List[str] = []
        params: List[Any] = []

        if level is not None:
            clauses.append("level = ?")
            params.append(level.value)
        if category is not None:
            clauses.append("category = ?")
            params.append(category.value)
        if user and user.strip():
            clauses.append("LOWER(user) LIKE ?")
            params.append(f"%{user.strip().lower()}%")
        if search and search.strip():
            q = f"%{search.strip().lower()}%"
            clauses.append(
                "(LOWER(user) LIKE ? OR LOWER(action) LIKE ? OR LOWER(message) LIKE ? "
                "OR LOWER(COALESCE(post_id, '')) LIKE ? OR LOWER(details) LIKE ?)"
            )
            params.extend([q, q, q, q, q])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)

        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                f"SELECT * FROM logs {where_sql} ORDER BY timestamp DESC, rowid DESC LIMIT ?",
                params,
            ).fetchall()
            return [_row_to_log(r) for r in rows]

    def clear(self) -> int:
        """Clear all stored log entries and return how many were removed."""
        with get_connection(self.db_path) as conn:
            count = conn.execute("SELECT COUNT(*) FROM logs").fetchone()[0]
            conn.execute("DELETE FROM logs")
            return int(count)
