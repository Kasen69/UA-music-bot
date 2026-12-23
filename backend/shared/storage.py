"""SQLite-backed PostStorage (table `posts`: name, description, tags, created_at, updated_at, ...)."""

import json
import sqlite3
from pathlib import Path
from typing import List, Optional

from shared.config import DB_PATH
from shared.db import ensure_database, get_connection
from shared.models import PostItem, PostSource, PostStatus, PostType


def _resolve_db_path(file_path: Optional[Path] = None, db_path: Optional[Path] = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    if file_path is not None:
        p = Path(file_path)
        return p.with_suffix(".db") if p.suffix.lower() == ".json" else p
    return Path(DB_PATH)


def _row_to_post(row: sqlite3.Row) -> PostItem:
    try:
        tags = json.loads(row["tags"] or "[]")
        if not isinstance(tags, list):
            tags = []
    except json.JSONDecodeError:
        tags = []

    try:
        metadata = json.loads(row["metadata"] or "{}")
        if not isinstance(metadata, dict):
            metadata = {}
    except json.JSONDecodeError:
        metadata = {}

    raw_source = str(row["source_type"] or "song_text")
    try:
        source_type = PostSource(raw_source)
    except ValueError:
        source_type = PostSource.SONG_TEXT

    raw_status = str(row["status"] or "draft")
    try:
        status = PostStatus(raw_status)
    except ValueError:
        status = PostStatus.DRAFT

    row_keys = row.keys()
    raw_post_type = str(row["post_type"]) if "post_type" in row_keys and row["post_type"] else "music"
    try:
        post_type = PostType(raw_post_type)
    except ValueError:
        post_type = PostType.MUSIC

    scheduled_at = row["scheduled_at"] if "scheduled_at" in row_keys else None
    auto_publish = bool(row["auto_publish"]) if "auto_publish" in row_keys else False

    return PostItem(
        id=str(row["id"]),
        title=str(row["name"]),
        content=str(row["description"]),
        hashtags=[str(t) for t in tags],
        source_type=source_type,
        source_ref=str(row["source_ref"] or ""),
        status=status,
        post_type=post_type,
        scheduled_at=str(scheduled_at) if scheduled_at else None,
        auto_publish=auto_publish,
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
        review_notes=row["review_notes"],
        metadata=metadata,
    )


class PostStorage:
    """Manages reading and writing posts in SQLite (`posts` table)."""

    def __init__(self, file_path: Optional[Path] = None, db_path: Optional[Path] = None):
        self.db_path = _resolve_db_path(file_path=file_path, db_path=db_path)
        self.file_path = self.db_path
        ensure_database(self.db_path)

    def get_all(self) -> List[PostItem]:
        """Retrieve all posts ordered newest first."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM posts ORDER BY created_at DESC, rowid DESC"
            ).fetchall()
            return [_row_to_post(r) for r in rows]

    def get_by_id(self, post_id: str) -> Optional[PostItem]:
        """Find a post by its ID."""
        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
            return _row_to_post(row) if row else None

    def save(self, post: PostItem, author_id: Optional[int] = None) -> PostItem:
        """Insert a new post or update an existing one in SQLite."""
        with get_connection(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO posts (
                    id, name, description, tags, source_type, source_ref,
                    status, post_type, scheduled_at, auto_publish,
                    review_notes, metadata, author_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    description = excluded.description,
                    tags = excluded.tags,
                    source_type = excluded.source_type,
                    source_ref = excluded.source_ref,
                    status = excluded.status,
                    post_type = excluded.post_type,
                    scheduled_at = excluded.scheduled_at,
                    auto_publish = excluded.auto_publish,
                    review_notes = excluded.review_notes,
                    metadata = excluded.metadata,
                    author_id = COALESCE(posts.author_id, excluded.author_id),
                    updated_at = excluded.updated_at
                """,
                (
                    post.id,
                    post.title,
                    post.content,
                    json.dumps(post.hashtags, ensure_ascii=False),
                    post.source_type.value,
                    post.source_ref,
                    post.status.value,
                    post.post_type.value,
                    post.scheduled_at,
                    int(bool(post.auto_publish)),
                    post.review_notes,
                    json.dumps(post.metadata, ensure_ascii=False),
                    author_id,
                    post.created_at,
                    post.updated_at,
                ),
            )
        return post

    def update(
        self,
        post_id: str,
        new_content: Optional[str] = None,
        new_title: Optional[str] = None,
        new_hashtags: Optional[List[str]] = None,
        new_status: Optional[PostStatus] = None,
        review_notes: Optional[str] = None,
        post_type: Optional[PostType] = None,
        scheduled_at: Optional[str] = None,
        clear_schedule: bool = False,
        auto_publish: Optional[bool] = None,
    ) -> Optional[PostItem]:
        """Update an existing post in SQLite."""
        post = self.get_by_id(post_id)
        if not post:
            return None

        post.update_content(
            new_content=new_content,
            new_title=new_title,
            new_hashtags=new_hashtags,
            new_status=new_status,
            notes=review_notes,
            post_type=post_type,
            scheduled_at=scheduled_at,
            clear_schedule=clear_schedule,
            auto_publish=auto_publish,
        )
        return self.save(post)

    def get_due_for_auto_publish(self, now_iso: str) -> List[PostItem]:
        """Return APPROVED posts with auto_publish=1 whose scheduled_at <= now_iso."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM posts
                WHERE status = 'approved'
                  AND auto_publish = 1
                  AND scheduled_at IS NOT NULL
                  AND scheduled_at <= ?
                ORDER BY scheduled_at ASC
                """,
                (now_iso,),
            ).fetchall()
            return [_row_to_post(r) for r in rows]

    def delete(self, post_id: str) -> bool:
        """Delete a post by ID."""
        with get_connection(self.db_path) as conn:
            cur = conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
            return cur.rowcount > 0

    def filter_by_status(self, status: PostStatus) -> List[PostItem]:
        """Get posts filtered by review status."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM posts WHERE status = ? ORDER BY created_at DESC, rowid DESC",
                (status.value,),
            ).fetchall()
            return [_row_to_post(r) for r in rows]
