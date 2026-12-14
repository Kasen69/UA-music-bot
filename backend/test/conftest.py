"""Shared pytest fixtures for UA Music backend tests."""

from pathlib import Path
from typing import Any, Dict, Optional

import pytest
from fastapi.testclient import TestClient

from api.dependencies import get_post_service
from api.main import create_app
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


@pytest.fixture
def api_client(post_service: PostGeneratorService) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_post_service] = lambda: post_service
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
