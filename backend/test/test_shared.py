"""Tests for reusable modules in backend/shared."""

from pathlib import Path
from PIL import Image

from shared.memory import free_memory
from shared.models import PostItem, PostSource, PostStatus
from shared.services.gemini_service import GeminiService
from shared.services.music import (
    extract_metadata,
    has_embedded_cover,
    is_image,
    is_mp3,
    prepare_cover_images,
    update_mp3_metadata,
)
from shared.services.youtube_service import YouTubeService
from shared.storage import PostStorage


def test_post_storage_crud(temp_storage: PostStorage):
    post = PostItem(
        id="test_post_1",
        title="Тестовий заголовок",
        content="Тестовий контент",
        hashtags=["#UAMusic"],
        source_type=PostSource.SONG_TEXT,
        source_ref="Скрябін - Старі фотографії",
    )

    saved = temp_storage.save(post)
    assert saved.id == "test_post_1"
    assert len(temp_storage.get_all()) == 1

    fetched = temp_storage.get_by_id("test_post_1")
    assert fetched is not None
    assert fetched.title == "Тестовий заголовок"

    updated = temp_storage.update(
        "test_post_1",
        new_content="Оновлений контент",
        new_status=PostStatus.APPROVED,
        review_notes="Готово до публікації",
    )
    assert updated is not None
    assert updated.content == "Оновлений контент"
    assert updated.status == PostStatus.APPROVED
    assert updated.review_notes == "Готово до публікації"

    approved_posts = temp_storage.filter_by_status(PostStatus.APPROVED)
    assert len(approved_posts) == 1
    assert temp_storage.filter_by_status(PostStatus.DRAFT) == []

    assert temp_storage.delete("test_post_1") is True
    assert temp_storage.delete("test_post_1") is False
    assert temp_storage.get_all() == []


def test_youtube_url_detection():
    assert YouTubeService.is_youtube_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert YouTubeService.is_youtube_url("https://youtu.be/dQw4w9WgXcQ")
    assert YouTubeService.is_youtube_url("https://music.youtube.com/watch?v=abc123")
    assert not YouTubeService.is_youtube_url("Океан Ельзи - Обійми")
    assert not YouTubeService.is_youtube_url("https://example.com/song")


def test_music_file_validators():
    assert is_mp3("track.mp3")
    assert is_mp3("TRACK.MP3")
    assert not is_mp3("track.wav")

    assert is_image("cover.jpg")
    assert is_image("cover.PNG")
    assert is_image("cover.webp")
    assert not is_image("archive.zip")


def test_prepare_cover_images(tmp_path: Path):
    source_png = tmp_path / "raw_cover.png"
    img = Image.new("RGBA", (1500, 1500), (120, 40, 200, 180))
    img.save(source_png, format="PNG")

    embedded_path, thumb_path = prepare_cover_images(source_png, tmp_path)

    assert embedded_path.exists()
    assert thumb_path.exists()

    with Image.open(embedded_path) as emb:
        assert emb.format == "JPEG"
        assert emb.size == (1000, 1000)

    with Image.open(thumb_path) as th:
        assert th.format == "JPEG"
        assert th.size == (320, 320)


def test_gemini_parse_structured_post():
    service = GeminiService(api_key="test-dummy-key")

    fenced = '```json\n{"title": "Трек дня", "content": "Гарний текст", "hashtags": ["#UA"]}\n```'
    parsed_fenced = service._parse_structured_post(fenced, default_title="Default")
    assert parsed_fenced["title"] == "Трек дня"
    assert parsed_fenced["content"] == "Гарний текст"
    assert parsed_fenced["hashtags"] == ["#UA"]

    plain = "Заголовок поста\nОсновний текст із тегами #Rock #Ukraine"
    parsed_plain = service._parse_structured_post(plain, default_title="Default")
    assert parsed_plain["title"] == "Заголовок поста"
    assert "#Rock" in parsed_plain["hashtags"]
    assert "#Ukraine" in parsed_plain["hashtags"]


def test_update_mp3_metadata_sets_title_performer_and_cover(tmp_path: Path):
    mp3_file = tmp_path / "sample.mp3"
    mp3_file.write_bytes(b"\xff\xfb\x90\x00" + b"\x00" * 512)

    cover_jpg = tmp_path / "cover.jpg"
    Image.new("RGB", (300, 300), (80, 120, 200)).save(cover_jpg, format="JPEG")

    update_mp3_metadata(
        mp3_path=mp3_file,
        title="Обійми",
        performer="Океан Ельзи",
        jpeg_cover_path=cover_jpg,
    )

    title, performer = extract_metadata(mp3_file)
    assert title == "Обійми"
    assert performer == "Океан Ельзи"
    assert has_embedded_cover(mp3_file) is True


def test_free_memory_runs_safely():
    free_memory()
