"""
SQLite database layer for UA Music.

Tables:
- users:    id, login, hashed_password, username, role, is_active, created_at, updated_at
- posts:    id, name, description, tags, source_type, source_ref, status,
            review_notes, metadata, author_id, created_at, updated_at
- logs:     id, timestamp, user, user_id, level, category, action, message, post_id, details
- sessions: token_hash, user_id, expires_at, created_at
"""

import json
import logging
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from shared.config import (
    DB_PATH,
    DEFAULT_ADMIN_LOGIN,
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USERNAME,
    LOGS_FILE,
    STORAGE_FILE,
)

logger = logging.getLogger(__name__)

_INIT_LOCK = threading.RLock()
_INITIALIZED_DBS: set[str] = set()

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    login TEXT NOT NULL UNIQUE COLLATE NOCASE,
    hashed_password TEXT NOT NULL,
    username TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'editor',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS posts (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '[]',
    source_type TEXT NOT NULL DEFAULT 'song_text',
    source_ref TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft',
    post_type TEXT NOT NULL DEFAULT 'music',
    scheduled_at TEXT,
    auto_publish INTEGER NOT NULL DEFAULT 0,
    review_notes TEXT,
    metadata TEXT NOT NULL DEFAULT '{}',
    author_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(status);
CREATE INDEX IF NOT EXISTS idx_posts_created_at ON posts(created_at DESC);

CREATE TABLE IF NOT EXISTS logs (
    id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    user TEXT NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    level TEXT NOT NULL DEFAULT 'info',
    category TEXT NOT NULL DEFAULT 'system',
    action TEXT NOT NULL,
    message TEXT NOT NULL,
    post_id TEXT,
    details TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_logs_category ON logs(category);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);
"""


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def get_connection(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    """Open a SQLite connection with automatic commit/rollback."""
    resolved = Path(db_path or DB_PATH)
    ensure_database(resolved)
    conn = _connect(resolved)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _migrate_legacy_json(conn: sqlite3.Connection, db_path: Path) -> None:
    """
    One-time import of existing posts.json and logs.json into SQLite
    when migrating the default production database.
    """
    try:
        is_default_db = db_path.resolve() == Path(DB_PATH).resolve()
    except OSError:
        is_default_db = False

    if not is_default_db:
        return

    post_count = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
    if post_count == 0 and Path(STORAGE_FILE).is_file():
        try:
            raw_posts = json.loads(Path(STORAGE_FILE).read_text(encoding="utf-8"))
            if isinstance(raw_posts, list):
                now = datetime.now(timezone.utc).isoformat()
                for item in raw_posts:
                    if not isinstance(item, dict) or not item.get("id"):
                        continue
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO posts (
                            id, name, description, tags, source_type, source_ref,
                            status, review_notes, metadata, author_id, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(item["id"]),
                            str(item.get("title") or item.get("name") or "Untitled"),
                            str(item.get("content") or item.get("description") or ""),
                            json.dumps(item.get("hashtags") or item.get("tags") or [], ensure_ascii=False),
                            str(item.get("source_type") or "song_text"),
                            str(item.get("source_ref") or ""),
                            str(item.get("status") or "draft"),
                            item.get("review_notes"),
                            json.dumps(item.get("metadata") or {}, ensure_ascii=False),
                            None,
                            str(item.get("created_at") or now),
                            str(item.get("updated_at") or now),
                        ),
                    )
                logger.info("Migrated %d legacy posts from %s to SQLite.", len(raw_posts), STORAGE_FILE)
        except Exception as exc:
            logger.warning("Failed to migrate legacy posts.json: %s", exc)

    log_count = conn.execute("SELECT COUNT(*) FROM logs").fetchone()[0]
    if log_count == 0 and Path(LOGS_FILE).is_file():
        try:
            raw_logs = json.loads(Path(LOGS_FILE).read_text(encoding="utf-8"))
            if isinstance(raw_logs, list):
                now = datetime.now(timezone.utc).isoformat()
                for item in raw_logs:
                    if not isinstance(item, dict) or not item.get("id"):
                        continue
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO logs (
                            id, timestamp, user, user_id, level, category,
                            action, message, post_id, details
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(item["id"]),
                            str(item.get("timestamp") or now),
                            str(item.get("user") or "Web UI"),
                            None,
                            str(item.get("level") or "info"),
                            str(item.get("category") or "system"),
                            str(item.get("action") or "event"),
                            str(item.get("message") or ""),
                            item.get("post_id"),
                            json.dumps(item.get("details") or {}, ensure_ascii=False),
                        ),
                    )
                logger.info("Migrated %d legacy logs from %s to SQLite.", len(raw_logs), LOGS_FILE)
        except Exception as exc:
            logger.warning("Failed to migrate legacy logs.json: %s", exc)


def _seed_default_admin(conn: sqlite3.Connection) -> None:
    """Create the initial admin account if the users table is empty."""
    user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count > 0:
        return

    from shared.security import hash_password

    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO users (login, hashed_password, username, role, is_active, created_at, updated_at)
        VALUES (?, ?, ?, 'admin', 1, ?, ?)
        """,
        (
            DEFAULT_ADMIN_LOGIN.strip().lower(),
            hash_password(DEFAULT_ADMIN_PASSWORD),
            DEFAULT_ADMIN_USERNAME.strip() or "@Kasen69",
            now,
            now,
        ),
    )
    logger.info("Seeded default admin account '%s' (%s).", DEFAULT_ADMIN_LOGIN, DEFAULT_ADMIN_USERNAME)


def _migrate_schema_columns(conn: sqlite3.Connection) -> None:
    """Safely add new columns to existing SQLite databases without losing data."""
    existing_cols = {row[1] for row in conn.execute("PRAGMA table_info(posts)").fetchall()}
    migrations = [
        ("post_type", "ALTER TABLE posts ADD COLUMN post_type TEXT NOT NULL DEFAULT 'music'"),
        ("scheduled_at", "ALTER TABLE posts ADD COLUMN scheduled_at TEXT"),
        ("auto_publish", "ALTER TABLE posts ADD COLUMN auto_publish INTEGER NOT NULL DEFAULT 0"),
    ]
    for col_name, sql in migrations:
        if col_name not in existing_cols:
            conn.execute(sql)
            logger.info("Added missing column posts.%s to SQLite database.", col_name)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_posts_scheduled_at ON posts(scheduled_at)")


def ensure_database(db_path: Optional[Path] = None) -> Path:
    """Initialize SQLite schema, migrate legacy JSON once, and seed default admin."""
    resolved = Path(db_path or DB_PATH)
    key = str(resolved.resolve())
    with _INIT_LOCK:
        if key in _INITIALIZED_DBS and resolved.exists():
            return resolved
        conn = _connect(resolved)
        try:
            conn.executescript(SCHEMA_SQL)
            _migrate_schema_columns(conn)
            _seed_default_admin(conn)
            _migrate_legacy_json(conn, resolved)
            conn.commit()
            _INITIALIZED_DBS.add(key)
        finally:
            conn.close()
    return resolved
