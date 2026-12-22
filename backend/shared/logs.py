import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from shared.config import LOGS_FILE
from shared.models import LogCategory, LogEntry, LogLevel


class LogStorage:
    """Persists recent application and Telegram activity logs in a JSON file."""

    def __init__(self, file_path: Optional[Path] = None, max_entries: int = 500):
        self.file_path = Path(file_path or LOGS_FILE)
        self.max_entries = max_entries
        self._ensure_file()

    def _ensure_file(self) -> None:
        if not self.file_path.exists():
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            self._write_raw([])

    def _read_raw(self) -> List[Dict[str, Any]]:
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except (json.JSONDecodeError, FileNotFoundError):
            return []

    def _write_raw(self, data: List[Dict[str, Any]]) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def add(
        self,
        action: str,
        message: str,
        user: str = "Web UI",
        level: LogLevel = LogLevel.INFO,
        category: LogCategory = LogCategory.SYSTEM,
        post_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> LogEntry:
        """Append a new log entry (newest first) and trim to max_entries."""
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
        raw = self._read_raw()
        raw.insert(0, entry.model_dump(mode="json"))
        if len(raw) > self.max_entries:
            raw = raw[: self.max_entries]
        self._write_raw(raw)
        return entry

    def get_all(
        self,
        level: Optional[LogLevel] = None,
        category: Optional[LogCategory] = None,
        user: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 200,
    ) -> List[LogEntry]:
        """Return filtered log entries (newest first)."""
        entries: List[LogEntry] = []
        user_query = (user or "").strip().lower()
        query = (search or "").strip().lower()

        for item in self._read_raw():
            try:
                entry = LogEntry.model_validate(item)
            except Exception:
                continue

            if level is not None and entry.level != level:
                continue
            if category is not None and entry.category != category:
                continue
            if user_query and user_query not in entry.user.lower():
                continue
            if query:
                haystack = " ".join(
                    [
                        entry.user,
                        entry.action,
                        entry.message,
                        entry.post_id or "",
                        json.dumps(entry.details, ensure_ascii=False),
                    ]
                ).lower()
                if query not in haystack:
                    continue

            entries.append(entry)
            if len(entries) >= limit:
                break

        return entries

    def clear(self) -> int:
        """Clear all stored log entries and return how many were removed."""
        count = len(self._read_raw())
        self._write_raw([])
        return count
