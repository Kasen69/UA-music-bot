from functools import lru_cache
from typing import Optional

from fastapi import Header

from shared.logs import LogStorage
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


def get_actor(x_user: Optional[str] = Header(default=None, alias="X-User")) -> str:
    """Extract acting user name from X-User request header with sensible fallback."""
    if x_user and x_user.strip():
        return x_user.strip()[:64]
    return "Web UI"
