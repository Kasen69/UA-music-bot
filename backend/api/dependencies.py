"""Dependency injection providers for FastAPI routes."""

from functools import lru_cache

from shared.services.post_generator import PostGeneratorService


@lru_cache(maxsize=1)
def get_post_service() -> PostGeneratorService:
    """Return a shared PostGeneratorService instance."""
    return PostGeneratorService()
