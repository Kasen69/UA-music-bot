"""Integration tests for FastAPI endpoints in backend/api."""

import io
from PIL import Image
from fastapi.testclient import TestClient


def test_health_endpoints(api_client: TestClient):
    root_resp = api_client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json()["status"] == "ok"

    health_resp = api_client.get("/health")
    assert health_resp.status_code == 200
    body = health_resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "ua-music-api"


def test_posts_crud_lifecycle(api_client: TestClient):
    # Initially empty
    resp = api_client.get("/api/v1/posts")
    assert resp.status_code == 200
    assert resp.json() == []

    # Create manual post
    create_resp = api_client.post(
        "/api/v1/posts",
        json={
            "title": "Новий реліз",
            "content": "Опис нового українського треку.",
            "hashtags": ["#UAMusic", "#NewRelease"],
            "source_type": "song_text",
            "source_ref": "Артист - Трек",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    post_id = created["id"]
    assert created["title"] == "Новий реліз"
    assert created["status"] == "draft"

    # Fetch by ID
    get_resp = api_client.get(f"/api/v1/posts/{post_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == post_id

    # Update post
    patch_resp = api_client.patch(
        f"/api/v1/posts/{post_id}",
        json={
            "title": "Оновлений реліз",
            "content": "Відредагований текст поста.",
            "status": "reviewed",
            "review_notes": "Перевірено редактором",
        },
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["title"] == "Оновлений реліз"
    assert updated["status"] == "reviewed"
    assert updated["review_notes"] == "Перевірено редактором"

    # Approve post
    approve_resp = api_client.post(
        f"/api/v1/posts/{post_id}/approve",
        json={"notes": "Узгоджено на вечірній слот"},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"

    # Filter by status
    filtered_approved = api_client.get("/api/v1/posts", params={"status": "approved"})
    assert filtered_approved.status_code == 200
    assert len(filtered_approved.json()) == 1

    filtered_draft = api_client.get("/api/v1/posts", params={"status": "draft"})
    assert filtered_draft.status_code == 200
    assert filtered_draft.json() == []

    # Delete post
    del_resp = api_client.delete(f"/api/v1/posts/{post_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["id"] == post_id

    # Confirm 404 after deletion
    not_found = api_client.get(f"/api/v1/posts/{post_id}")
    assert not_found.status_code == 404


def test_generate_song_post_endpoint(api_client: TestClient):
    resp = api_client.post(
        "/api/v1/posts/generate/song",
        json={
            "query": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "custom_instructions": "Зроби акцент на емоційності",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["id"].startswith("song_")
    assert data["source_type"] == "youtube"
    assert "Океан Ельзи" in data["title"]


def test_generate_image_post_endpoint(api_client: TestClient):
    buf = io.BytesIO()
    Image.new("RGB", (200, 200), (30, 144, 255)).save(buf, format="PNG")
    buf.seek(0)

    resp = api_client.post(
        "/api/v1/posts/generate/image",
        files={"file": ("cover.png", buf, "image/png")},
        data={"custom_instructions": "Опиши сині відтінки"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["id"].startswith("img_")
    assert data["source_type"] == "image"
    assert "Опиши сині відтінки" in data["content"]


def test_generate_image_rejects_unsupported_extension(api_client: TestClient):
    resp = api_client.post(
        "/api/v1/posts/generate/image",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert resp.status_code == 400


def test_missing_post_returns_404(api_client: TestClient):
    assert api_client.get("/api/v1/posts/nonexistent").status_code == 404
    assert api_client.patch("/api/v1/posts/nonexistent", json={"title": "x"}).status_code == 404
    assert api_client.post("/api/v1/posts/nonexistent/approve").status_code == 404
    assert api_client.delete("/api/v1/posts/nonexistent").status_code == 404
