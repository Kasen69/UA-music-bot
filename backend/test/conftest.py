"""Shared pytest fixtures for UA Music backend tests."""

from pathlib import Path
from typing import Any, Dict, Optional

import pytest
from fastapi.testclient import TestClient

from api.dependencies import get_log_storage, get_post_service, get_telegram_service
from api.main import create_app
from shared.logs import LogStorage
from shared.models import PostItem
from shared.services.post_generator import PostGeneratorService
from shared.services.youtube_service import YouTubeService
from shared.storage import PostStorage


class FakeGeminiService:
    """Deterministic stub for GeminiService used in unit/integration tests."""

    def generate_song_post(
        self,
        song_info: Dict[str, Any],
        custom_instructions: Optional[str] = None,
    ) -> Dict[str, Any]:
        title = song_info.get("title", "Невідомий трек")
        return {
            "title": f"Огляд: {title}",
            "content": f"«Цитата з треку»\n\n🖤 Атмосферний огляд треку {title}.",
            "hashtags": ["#UAMusic", "#УкраїнськаМузика"],
        }

    def analyze_image_and_generate_post(
        self,
        image_path: str,
        user_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        assert Path(image_path).is_file(), "Temporary image must exist during analysis"
        return {
            "title": "Естетика обкладинки",
            "content": f"Атмосферний розбір візуалу ({user_prompt or 'стандартний'}).",
            "hashtags": ["#CoverArt", "#UAMusic"],
        }


class FakeYouTubeService(YouTubeService):
    """Deterministic stub avoiding external network calls."""

    def extract_song_info(self, url_or_query: str) -> Dict[str, Any]:
        return {
            "title": "Океан Ельзи - Обійми",
            "artist": "Океан Ельзи",
            "channel": "Okean Elzy",
            "description": "Офіційне відео",
            "duration": 225,
            "url": url_or_query,
            "tags": ["ukrainian", "rock"],
            "thumbnail": "https://example.com/thumb.jpg",
            "view_count": 1000000,
        }


@pytest.fixture
def temp_storage(tmp_path: Path) -> PostStorage:
    return PostStorage(file_path=tmp_path / "posts.json")


@pytest.fixture
def post_service(temp_storage: PostStorage) -> PostGeneratorService:
    return PostGeneratorService(
        storage=temp_storage,
        gemini_service=FakeGeminiService(),  # type: ignore[arg-type]
        youtube_service=FakeYouTubeService(),
    )


class FakeTelegramService:
    """Deterministic stub avoiding external Telegram Bot API calls."""

    def __init__(self, media_dir: Path):
        self.media_dir = media_dir
        self.deleted_post_ids: set[str] = set()

    async def get_status(self) -> Dict[str, Any]:
        return {
            "bot_configured": True,
            "channel_username": "@uaoldmusic",
            "manager_id": 879144294,
            "connected": True,
            "bot_username": "@ua_music_test_bot",
            "bot_name": "UA Music Test Bot",
            "error": None,
        }

    async def publish_post(
        self,
        post: PostItem,
        target: str = "channel",
        chat_id: Optional[Any] = None,
    ) -> Dict[str, Any]:
        dest = chat_id or ("@uaoldmusic" if target == "channel" else "879144294")
        has_image = bool(post.metadata.get("image_stored_name"))
        has_audio = bool(post.metadata.get("audio_stored_name"))
        message_ids = [42, 43] if has_audio else [42]
        return {
            "telegram_message_id": message_ids[0],
            "telegram_message_ids": message_ids,
            "chat_id": str(dest),
            "target": target,
            "has_image": has_image,
            "has_audio": has_audio,
        }

    async def check_posts_exist(self, posts: list[PostItem]) -> Dict[str, Optional[bool]]:
        return {
            post.id: (False if post.id in self.deleted_post_ids else True)
            for post in posts
        }


@pytest.fixture
def telegram_service(tmp_path: Path) -> FakeTelegramService:
    return FakeTelegramService(media_dir=tmp_path / "media")


@pytest.fixture
def temp_log_storage(tmp_path: Path) -> LogStorage:
    return LogStorage(file_path=tmp_path / "logs.json")


@pytest.fixture
def api_client(
    post_service: PostGeneratorService,
    telegram_service: FakeTelegramService,
    temp_log_storage: LogStorage,
) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_post_service] = lambda: post_service
    app.dependency_overrides[get_telegram_service] = lambda: telegram_service
    app.dependency_overrides[get_log_storage] = lambda: temp_log_storage
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
