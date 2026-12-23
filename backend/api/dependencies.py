from functools import lru_cache
from typing import Optional

from fastapi import Depends, Header, HTTPException, Query, status

from shared.auth_service import AuthService
from shared.logs import LogStorage
from shared.models import UserPublic, UserRole
from shared.services.post_generator import PostGeneratorService
from shared.services.telegram_service import TelegramService


@lru_cache(maxsize=1)
def get_post_service() -> PostGeneratorService:
    """Return a shared PostGeneratorService instance."""
    return PostGeneratorService()


@lru_cache(maxsize=1)
def get_telegram_service() -> TelegramService:
    """Return a shared TelegramService instance."""
    return TelegramService()


@lru_cache(maxsize=1)
def get_log_storage() -> LogStorage:
    """Return a shared LogStorage instance."""
    return LogStorage()


@lru_cache(maxsize=1)
def get_auth_service() -> AuthService:
    """Return a shared AuthService instance."""
    return AuthService()


def extract_bearer_token(
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
) -> Optional[str]:
    """Extract Bearer token from Authorization header or ?token= query param (for media tags)."""
    if authorization:
        parts = authorization.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    if token and token.strip():
        return token.strip()
    return None


def get_current_user(
    raw_token: Optional[str] = Depends(extract_bearer_token),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserPublic:
    """Require a valid team session token and return the authenticated user."""
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = auth_service.get_user_by_token(raw_token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_admin(
    current_user: UserPublic = Depends(get_current_user),
) -> UserPublic:
    """Require that the authenticated user has the admin role."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


def get_actor(
    current_user: UserPublic = Depends(get_current_user),
) -> str:
    """Return the authenticated team member's username for activity logging."""
    return current_user.username
