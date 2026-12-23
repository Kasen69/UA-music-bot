"""Integration tests for FastAPI endpoints in backend/api."""

import io
from PIL import Image
from fastapi.testclient import TestClient

from shared.config import DEFAULT_ADMIN_LOGIN, DEFAULT_ADMIN_PASSWORD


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
    assert api_client.post("/api/v1/posts/nonexistent/publish").status_code == 404
    assert api_client.delete("/api/v1/posts/nonexistent").status_code == 404


def test_telegram_status_and_publish(api_client: TestClient):
    status_resp = api_client.get("/api/v1/telegram/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["connected"] is True
    assert status_data["channel_username"] == "@uaoldmusic"

    create_resp = api_client.post(
        "/api/v1/posts",
        json={
            "title": "Тестовий пост для каналу",
            "content": "Текст поста для публікації в Telegram.",
            "hashtags": ["#UAMusic"],
        },
    )
    assert create_resp.status_code == 201
    post_id = create_resp.json()["id"]

    # Update hashtags as well
    patch_resp = api_client.patch(
        f"/api/v1/posts/{post_id}",
        json={"hashtags": ["#UAMusic", "#Test"]},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["hashtags"] == ["#UAMusic", "#Test"]

    # Send preview to manager (stays draft)
    mgr_resp = api_client.post(
        f"/api/v1/posts/{post_id}/publish",
        json={"target": "manager"},
    )
    assert mgr_resp.status_code == 200
    assert mgr_resp.json()["post"]["status"] == "draft"
    assert mgr_resp.json()["telegram_message_id"] == 42

    # Publish to channel (updates status to published)
    pub_resp = api_client.post(
        f"/api/v1/posts/{post_id}/publish",
        json={"target": "channel"},
    )
    assert pub_resp.status_code == 200
    assert pub_resp.json()["post"]["status"] == "published"
    assert pub_resp.json()["chat_id"] == "@uaoldmusic"


def test_sync_telegram_reverts_deleted_post_to_draft(api_client: TestClient, telegram_service):
    create_resp = api_client.post(
        "/api/v1/posts",
        json={
            "title": "Пост для синхронізації",
            "content": "Текст поста, який видалять у Telegram.",
            "hashtags": ["#UAMusic"],
        },
        headers={"X-User": "@Kasen69"},
    )
    assert create_resp.status_code == 201
    post_id = create_resp.json()["id"]

    pub_resp = api_client.post(
        f"/api/v1/posts/{post_id}/publish",
        json={"target": "channel"},
        headers={"X-User": "@Kasen69"},
    )
    assert pub_resp.status_code == 200
    assert pub_resp.json()["post"]["status"] == "published"

    # Simulate the message being deleted from Telegram
    telegram_service.deleted_post_ids.add(post_id)

    sync_resp = api_client.post("/api/v1/posts/sync-telegram", headers={"X-User": "@Kasen69"})
    assert sync_resp.status_code == 200
    sync_data = sync_resp.json()
    assert sync_data["checked"] == 1
    assert sync_data["reverted_count"] == 1
    assert sync_data["reverted_ids"] == [post_id]

    refetched = api_client.get(f"/api/v1/posts/{post_id}")
    assert refetched.status_code == 200
    assert refetched.json()["status"] == "draft"
    assert "telegram_message_id" not in refetched.json()["metadata"]

    logs_resp = api_client.get("/api/v1/logs", params={"category": "telegram"})
    assert logs_resp.status_code == 200
    actions = [entry["action"] for entry in logs_resp.json()]
    assert "post.reverted_to_draft" in actions


def test_post_audio_upload_publish_and_delete(api_client: TestClient):
    create_resp = api_client.post(
        "/api/v1/posts",
        json={
            "title": "Музичний пост",
            "content": "Пост із прикріпленим аудіофайлом.",
            "hashtags": ["#UAMusic"],
        },
        headers={"X-User": "@vovakiriliuk"},
    )
    assert create_resp.status_code == 201
    post_id = create_resp.json()["id"]

    # Reject unsupported audio format
    bad_resp = api_client.post(
        f"/api/v1/posts/{post_id}/audio",
        files={"file": ("readme.txt", b"not audio", "text/plain")},
    )
    assert bad_resp.status_code == 400

    # Upload audio file
    upload_resp = api_client.post(
        f"/api/v1/posts/{post_id}/audio",
        files={"file": ("track.mp3", b"ID3fake-mp3-bytes", "audio/mpeg")},
        headers={"X-User": "@vovakiriliuk"},
    )
    assert upload_resp.status_code == 200
    uploaded = upload_resp.json()
    assert uploaded["metadata"]["audio_filename"] == "track.mp3"
    assert uploaded["metadata"]["audio_size"] == len(b"ID3fake-mp3-bytes")

    # Stream uploaded audio
    stream_resp = api_client.get(f"/api/v1/posts/{post_id}/audio")
    assert stream_resp.status_code == 200
    assert stream_resp.content == b"ID3fake-mp3-bytes"

    # Publish with audio (audio sent in the next message -> 2 message IDs)
    pub_resp = api_client.post(
        f"/api/v1/posts/{post_id}/publish",
        json={"target": "channel"},
        headers={"X-User": "@vovakiriliuk"},
    )
    assert pub_resp.status_code == 200
    assert pub_resp.json()["has_audio"] is True
    assert pub_resp.json()["telegram_message_ids"] == [42, 43]

    # Delete audio
    del_audio_resp = api_client.delete(
        f"/api/v1/posts/{post_id}/audio",
        headers={"X-User": "@vovakiriliuk"},
    )
    assert del_audio_resp.status_code == 200
    assert "audio_filename" not in del_audio_resp.json()["metadata"]
    assert api_client.get(f"/api/v1/posts/{post_id}/audio").status_code == 404


def test_post_photo_with_text_and_audio_in_next_message(api_client: TestClient):
    create_resp = api_client.post(
        "/api/v1/posts",
        json={
            "title": "Пост із фото та треком",
            "content": "Фото йде разом із текстом, а трек — наступним повідомленням.",
            "hashtags": ["#UAMusic"],
        },
        headers={"X-User": "@Kasen69"},
    )
    assert create_resp.status_code == 201
    post_id = create_resp.json()["id"]

    # Reject invalid photo format
    bad_img = api_client.post(
        f"/api/v1/posts/{post_id}/image",
        files={"file": ("notes.txt", b"not-an-image", "text/plain")},
    )
    assert bad_img.status_code == 400

    # Upload photo
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), (120, 60, 200)).save(buf, format="PNG")
    img_bytes = buf.getvalue()

    img_resp = api_client.post(
        f"/api/v1/posts/{post_id}/image",
        files={"file": ("cover.png", img_bytes, "image/png")},
        headers={"X-User": "@Kasen69"},
    )
    assert img_resp.status_code == 200
    assert img_resp.json()["metadata"]["image_filename"] == "cover.png"

    # Stream photo
    get_img = api_client.get(f"/api/v1/posts/{post_id}/image")
    assert get_img.status_code == 200
    assert get_img.content == img_bytes

    # Attach audio too
    aud_resp = api_client.post(
        f"/api/v1/posts/{post_id}/audio",
        files={"file": ("track.mp3", b"ID3fake-mp3-bytes", "audio/mpeg")},
        headers={"X-User": "@Kasen69"},
    )
    assert aud_resp.status_code == 200

    # Publish: photo+text in message 1, audio in message 2
    pub_resp = api_client.post(
        f"/api/v1/posts/{post_id}/publish",
        json={"target": "channel"},
        headers={"X-User": "@Kasen69"},
    )
    assert pub_resp.status_code == 200
    body = pub_resp.json()
    assert body["has_image"] is True
    assert body["has_audio"] is True
    assert body["telegram_message_ids"] == [42, 43]

    # Delete photo
    del_img = api_client.delete(f"/api/v1/posts/{post_id}/image", headers={"X-User": "@Kasen69"})
    assert del_img.status_code == 200
    assert "image_stored_name" not in del_img.json()["metadata"]
    assert api_client.get(f"/api/v1/posts/{post_id}/image").status_code == 404


def test_post_multiple_photos_album_and_individual_delete(api_client: TestClient):
    create_resp = api_client.post(
        "/api/v1/posts",
        json={
            "title": "Альбомний пост",
            "content": "Кілька фото в одному пості + трек наступним повідомленням.",
            "hashtags": ["#UAMusic", "#Album"],
        },
        headers={"X-User": "@Kasen69"},
    )
    assert create_resp.status_code == 201
    post_id = create_resp.json()["id"]

    buf1 = io.BytesIO()
    Image.new("RGB", (200, 200), (200, 50, 50)).save(buf1, format="PNG")
    img1_bytes = buf1.getvalue()

    buf2 = io.BytesIO()
    Image.new("RGB", (200, 200), (50, 200, 50)).save(buf2, format="PNG")
    img2_bytes = buf2.getvalue()

    upload_resp = api_client.post(
        f"/api/v1/posts/{post_id}/images",
        files=[
            ("files", ("photo1.png", img1_bytes, "image/png")),
            ("files", ("photo2.png", img2_bytes, "image/png")),
        ],
        headers={"X-User": "@Kasen69"},
    )
    assert upload_resp.status_code == 200
    images = upload_resp.json()["metadata"]["images"]
    assert len(images) == 2
    assert images[0]["filename"] == "photo1.png"
    assert images[1]["filename"] == "photo2.png"

    # Stream second photo by image_id
    second_id = images[1]["id"]
    stream_resp = api_client.get(f"/api/v1/posts/{post_id}/images/{second_id}")
    assert stream_resp.status_code == 200
    assert stream_resp.content == img2_bytes

    # Attach audio and publish -> 2 album messages + 1 audio message = 3 message IDs
    api_client.post(
        f"/api/v1/posts/{post_id}/audio",
        files={"file": ("song.mp3", b"ID3fake-mp3", "audio/mpeg")},
        headers={"X-User": "@Kasen69"},
    )
    pub_resp = api_client.post(
        f"/api/v1/posts/{post_id}/publish",
        json={"target": "channel"},
        headers={"X-User": "@Kasen69"},
    )
    assert pub_resp.status_code == 200
    pub_body = pub_resp.json()
    assert pub_body["has_image"] is True
    assert pub_body["image_count"] == 2
    assert pub_body["has_audio"] is True
    assert pub_body["telegram_message_ids"] == [42, 43, 44]

    # Delete only the first photo; second remains
    first_id = images[0]["id"]
    del_one = api_client.delete(
        f"/api/v1/posts/{post_id}/images/{first_id}",
        headers={"X-User": "@Kasen69"},
    )
    assert del_one.status_code == 200
    remaining = del_one.json()["metadata"]["images"]
    assert len(remaining) == 1
    assert remaining[0]["id"] == second_id
    assert api_client.get(f"/api/v1/posts/{post_id}/images/{first_id}").status_code == 404
    assert api_client.get(f"/api/v1/posts/{post_id}/images/{second_id}").status_code == 200


def test_logs_endpoint_records_user_action_time_and_clear(api_client: TestClient):
    api_client.post(
        "/api/v1/posts",
        json={
            "title": "Лог-тест",
            "content": "Перевірка журналу дій.",
            "hashtags": ["#Test"],
        },
    )

    me = api_client.get("/api/v1/auth/me").json()
    logs_resp = api_client.get("/api/v1/logs", params={"user": me["username"]})
    assert logs_resp.status_code == 200
    entries = logs_resp.json()
    assert len(entries) >= 1
    assert entries[0]["user"] == me["username"]
    assert entries[0]["action"] == "post.created"
    assert entries[0]["timestamp"]

    clear_resp = api_client.delete("/api/v1/logs")
    assert clear_resp.status_code == 200
    assert clear_resp.json()["cleared"] >= 1


def test_team_auth_login_roles_and_logout(raw_api_client: TestClient):
    # Unauthenticated access to protected endpoints is rejected
    assert raw_api_client.get("/api/v1/posts").status_code == 401
    assert raw_api_client.get("/api/v1/logs").status_code == 401
    # Health stays public
    assert raw_api_client.get("/health").status_code == 200

    # Wrong password rejected
    bad_login = raw_api_client.post(
        "/api/v1/auth/login",
        json={"login": DEFAULT_ADMIN_LOGIN, "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Admin login succeeds
    admin_login = raw_api_client.post(
        "/api/v1/auth/login",
        json={"login": DEFAULT_ADMIN_LOGIN, "password": DEFAULT_ADMIN_PASSWORD},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Admin creates an editor teammate
    create_resp = raw_api_client.post(
        "/api/v1/auth/users",
        json={
            "login": "vova",
            "password": "secret123",
            "username": "@vovakiriliuk",
            "role": "editor",
        },
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    editor_id = create_resp.json()["id"]

    # Editor can log in and access posts, but cannot manage team users
    editor_login = raw_api_client.post(
        "/api/v1/auth/login",
        json={"login": "vova", "password": "secret123"},
    )
    assert editor_login.status_code == 200
    editor_token = editor_login.json()["access_token"]
    editor_headers = {"Authorization": f"Bearer {editor_token}"}

    assert raw_api_client.get("/api/v1/posts", headers=editor_headers).status_code == 200
    assert raw_api_client.get("/api/v1/auth/users", headers=editor_headers).status_code == 403

    # Logout revokes the token immediately
    assert raw_api_client.post("/api/v1/auth/logout", headers=editor_headers).status_code == 200
    assert raw_api_client.get("/api/v1/posts", headers=editor_headers).status_code == 401

    # Admin can delete teammate
    assert raw_api_client.delete(
        f"/api/v1/auth/users/{editor_id}",
        headers=admin_headers,
    ).status_code == 200


def test_scheduled_post_and_auto_publish_runner(api_client: TestClient):
    # 1. Create a due APPROVED post with auto_publish=True -> should be auto-published
    due_resp = api_client.post(
        "/api/v1/posts",
        json={
            "title": "Запланований пост Пн 18:00",
            "content": "Текст для автопублікації за графіком.",
            "hashtags": ["#UAMusic"],
            "status": "approved",
            "post_type": "music",
            "scheduled_at": "2020-01-01T16:00:00+00:00",
            "auto_publish": True,
        },
    )
    assert due_resp.status_code == 201
    due_id = due_resp.json()["id"]

    # 2. Create a due DRAFT post with auto_publish=True -> must NOT auto-publish
    draft_resp = api_client.post(
        "/api/v1/posts",
        json={
            "title": "Незатверджена чернетка Сб",
            "content": "Інтерактив ще не затверджений.",
            "hashtags": ["#UAMusic"],
            "status": "draft",
            "post_type": "interactive",
            "scheduled_at": "2020-01-01T16:00:00+00:00",
            "auto_publish": True,
        },
    )
    assert draft_resp.status_code == 201
    draft_id = draft_resp.json()["id"]

    # 3. Create a future APPROVED post -> must NOT auto-publish yet
    future_resp = api_client.post(
        "/api/v1/posts",
        json={
            "title": "Майбутній пост",
            "content": "Ще не настав час.",
            "hashtags": ["#UAMusic"],
            "status": "approved",
            "post_type": "music",
            "scheduled_at": "2099-01-01T16:00:00+00:00",
            "auto_publish": True,
        },
    )
    assert future_resp.status_code == 201
    future_id = future_resp.json()["id"]

    # Trigger scheduled auto-publish check
    run_resp = api_client.post("/api/v1/posts/run-scheduled")
    assert run_resp.status_code == 200
    body = run_resp.json()
    assert body["published_count"] == 1
    assert body["published_ids"] == [due_id]

    assert api_client.get(f"/api/v1/posts/{due_id}").json()["status"] == "published"
    assert api_client.get(f"/api/v1/posts/{draft_id}").json()["status"] == "draft"
    assert api_client.get(f"/api/v1/posts/{future_id}").json()["status"] == "approved"
