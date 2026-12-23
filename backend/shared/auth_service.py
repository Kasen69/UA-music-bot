"""Team authentication, user management, and session persistence backed by SQLite."""

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional, Tuple

from shared.config import DB_PATH, SESSION_TTL_DAYS
from shared.db import get_connection
from shared.models import UserPublic, UserRole
from shared.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)


def _row_to_user(row: sqlite3.Row) -> UserPublic:
    return UserPublic(
        id=int(row["id"]),
        login=str(row["login"]),
        username=str(row["username"]),
        role=UserRole(row["role"]) if row["role"] in ("admin", "editor") else UserRole.EDITOR,
        is_active=bool(row["is_active"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


class AuthService:
    """Handles team user accounts, password checks, and revocable Bearer sessions."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path or DB_PATH)

    def authenticate(self, login: str, password: str) -> Optional[Tuple[UserPublic, str]]:
        """Validate credentials and create a new session token."""
        clean_login = login.strip().lower()
        if not clean_login or not password:
            return None

        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE login = ?",
                (clean_login,),
            ).fetchone()
            if not row or not bool(row["is_active"]):
                return None
            if not verify_password(password, str(row["hashed_password"])):
                return None

            user = _row_to_user(row)
            token = generate_session_token()
            now = datetime.now(timezone.utc)
            expires = now + timedelta(days=SESSION_TTL_DAYS)

            conn.execute(
                """
                INSERT INTO sessions (token_hash, user_id, expires_at, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    hash_session_token(token),
                    user.id,
                    expires.isoformat(),
                    now.isoformat(),
                ),
            )
            return user, token

    def get_user_by_token(self, token: str) -> Optional[UserPublic]:
        """Resolve an active, non-expired Bearer token to a UserPublic."""
        if not token or not token.strip():
            return None

        token_hash = hash_session_token(token.strip())
        now_iso = datetime.now(timezone.utc).isoformat()

        with get_connection(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT u.*, s.expires_at
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if not row:
                return None
            if not bool(row["is_active"]):
                return None
            if str(row["expires_at"]) <= now_iso:
                conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
                return None
            return _row_to_user(row)

    def revoke_token(self, token: str) -> None:
        """Delete a session token (logout)."""
        if not token or not token.strip():
            return
        token_hash = hash_session_token(token.strip())
        with get_connection(self.db_path) as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))

    def list_users(self) -> List[UserPublic]:
        """Return all registered team members."""
        with get_connection(self.db_path) as conn:
            rows = conn.execute("SELECT * FROM users ORDER BY id ASC").fetchall()
            return [_row_to_user(r) for r in rows]

    def get_user_by_id(self, user_id: int) -> Optional[UserPublic]:
        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return _row_to_user(row) if row else None

    def create_user(
        self,
        login: str,
        password: str,
        username: str,
        role: UserRole = UserRole.EDITOR,
    ) -> UserPublic:
        """Create a new team member with a hashed password."""
        clean_login = login.strip().lower()
        clean_username = username.strip()
        if len(clean_login) < 2:
            raise ValueError("Login must be at least 2 characters.")
        if len(password) < 4:
            raise ValueError("Password must be at least 4 characters.")
        if not clean_username:
            raise ValueError("Username is required.")

        now = datetime.now(timezone.utc).isoformat()
        with get_connection(self.db_path) as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO users (login, hashed_password, username, role, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        clean_login,
                        hash_password(password),
                        clean_username,
                        role.value,
                        now,
                        now,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError(f'Login "{clean_login}" is already taken.') from exc

            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
            return _row_to_user(row)

    def update_user(
        self,
        user_id: int,
        username: Optional[str] = None,
        role: Optional[UserRole] = None,
        is_active: Optional[bool] = None,
        new_password: Optional[str] = None,
    ) -> Optional[UserPublic]:
        """Update a team member's profile, role, active state, or reset password."""
        with get_connection(self.db_path) as conn:
            existing = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not existing:
                return None

            updated_username = username.strip() if username is not None and username.strip() else existing["username"]
            updated_role = role.value if role is not None else existing["role"]
            updated_active = int(is_active) if is_active is not None else existing["is_active"]
            updated_hash = existing["hashed_password"]
            if new_password is not None and new_password.strip():
                if len(new_password) < 4:
                    raise ValueError("Password must be at least 4 characters.")
                updated_hash = hash_password(new_password)

            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                """
                UPDATE users
                SET username = ?, role = ?, is_active = ?, hashed_password = ?, updated_at = ?
                WHERE id = ?
                """,
                (updated_username, updated_role, updated_active, updated_hash, now, user_id),
            )
            if is_active is False:
                conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return _row_to_user(row)

    def change_own_password(self, user_id: int, current_password: str, new_password: str) -> bool:
        """Allow an authenticated user to change their own password."""
        if len(new_password) < 4:
            raise ValueError("New password must be at least 4 characters.")

        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                return False
            if not verify_password(current_password, str(row["hashed_password"])):
                raise ValueError("Current password is incorrect.")

            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                "UPDATE users SET hashed_password = ?, updated_at = ? WHERE id = ?",
                (hash_password(new_password), now, user_id),
            )
            return True

    def delete_user(self, user_id: int) -> bool:
        """Delete a team member and revoke all their sessions."""
        with get_connection(self.db_path) as conn:
            cur = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            return cur.rowcount > 0
