from functools import lru_cache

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
