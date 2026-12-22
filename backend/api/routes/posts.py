import asyncio
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse

from api.dependencies import (
    get_actor,
    get_log_storage,
    get_post_service,
    get_telegram_service,
)
from api.schemas import (
    MessageResponse,
    PostApproveRequest,
    PostCreateRequest,
    PostPublishRequest,
    PostPublishResponse,
    PostUpdateRequest,
    SongGenerateRequest,
    TelegramSyncResponse,
)
from shared.config import MAX_AUDIO_SIZE_BYTES, MAX_IMAGE_SIZE_BYTES, MEDIA_DIR
from shared.logs import LogStorage
from shared.memory import free_memory
from shared.models import LogCategory, LogLevel, PostItem, PostStatus
from shared.services.music import extract_metadata, is_audio, is_image, is_mp3
from shared.services.post_generator import PostGeneratorService
from shared.services.telegram_service import (
    TelegramService,
    resolve_post_audio_path,
    resolve_post_image_path,
)

router = APIRouter(prefix="/api/v1/posts", tags=["posts"])

_AUDIO_META_KEYS = (
    "audio_filename",
    "audio_stored_name",
    "audio_path",
    "audio_size",
    "audio_content_type",
    "audio_title",
    "audio_performer",
)

_IMAGE_META_KEYS = (
    "image_filename",
    "image_stored_name",
    "image_size",
    "image_content_type",
)


def _sanitize_filename(filename: str, default: str = "track.mp3") -> str:
    base = Path(filename.replace("\\", "/")).name or default
    cleaned = re.sub(r"[^A-Za-z0-9._\-\u0400-\u04FF ]+", "_", base).strip()
    return cleaned or default


def _get_media_dir(tg_service: TelegramService) -> Path:
    return Path(getattr(tg_service, "media_dir", MEDIA_DIR))


def _remove_post_audio_file(post: PostItem, media_dir: Path) -> None:
    audio_path = resolve_post_audio_path(post, media_dir=media_dir)
    if audio_path and audio_path.exists():
        try:
            audio_path.unlink()
        except OSError:
            pass


def _remove_post_image_file(post: PostItem, media_dir: Path) -> None:
    if not post.metadata.get("image_stored_name"):
        return
    image_path = resolve_post_image_path(post, media_dir=media_dir)
    if image_path and image_path.exists():
        try:
            image_path.unlink()
        except OSError:
            pass


@router.get("", response_model=List[PostItem])
async def list_posts(
    post_status: Optional[PostStatus] = Query(None, alias="status"),
    service: PostGeneratorService = Depends(get_post_service),
) -> List[PostItem]:
    """List all saved posts, optionally filtered by review status."""
    return service.get_all_posts(status=post_status)


@router.post("/sync-telegram", response_model=TelegramSyncResponse)
async def sync_telegram_posts(
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> TelegramSyncResponse:
    """
    Verify that all published posts still exist in Telegram.
    Any post confirmed deleted in Telegram is moved from PUBLISHED back to DRAFT.
    """
    published_posts = service.get_all_posts(status=PostStatus.PUBLISHED)
    if not published_posts:
        return TelegramSyncResponse(
            checked=0,
            reverted_count=0,
            reverted_ids=[],
            posts=service.get_all_posts(),
        )

    existence_map = await tg_service.check_posts_exist(published_posts)
    reverted_ids: List[str] = []

    for post in published_posts:
        if existence_map.get(post.id) is False:
            deleted_chat = post.metadata.get("telegram_chat_id", "")
            deleted_msg_id = post.metadata.get("telegram_message_id")

            post.metadata["last_deleted_telegram_chat_id"] = deleted_chat
            if deleted_msg_id is not None:
                post.metadata["last_deleted_telegram_message_id"] = deleted_msg_id
            post.metadata["reverted_to_draft_at"] = datetime.now(timezone.utc).isoformat()
            post.metadata.pop("telegram_message_id", None)
            post.metadata.pop("telegram_message_ids", None)
            post.metadata.pop("telegram_chat_id", None)

            post.update_content(new_status=PostStatus.DRAFT)
            service.storage.save(post)
            reverted_ids.append(post.id)

            log_storage.add(
                action="post.reverted_to_draft",
                message=(
                    f'Пост "{post.title}" видалено в Telegram ({deleted_chat or "channel"}) '
                    "— перенесено з published у draft"
                ),
                user="Telegram Sync",
                level=LogLevel.WARNING,
                category=LogCategory.TELEGRAM,
                post_id=post.id,
                details={
                    "triggered_by": actor,
                    "deleted_chat_id": deleted_chat,
                    "deleted_message_id": deleted_msg_id,
                },
            )

    return TelegramSyncResponse(
        checked=len(published_posts),
        reverted_count=len(reverted_ids),
        reverted_ids=reverted_ids,
        posts=service.get_all_posts(),
    )


@router.post("", response_model=PostItem, status_code=status.HTTP_201_CREATED)
async def create_post(
    payload: PostCreateRequest,
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Create and persist a manual post."""
    created = service.create_manual_post(
        title=payload.title,
        content=payload.content,
        hashtags=payload.hashtags,
        source_type=payload.source_type,
        source_ref=payload.source_ref,
        status=payload.status,
    )
    log_storage.add(
        action="post.created",
        message=f'Створено пост "{created.title}" ({created.status.value})',
        user=actor,
        level=LogLevel.SUCCESS,
        category=LogCategory.POST,
        post_id=created.id,
        details={"status": created.status.value, "source_type": created.source_type.value},
    )
    return created


@router.post("/generate/song", response_model=PostItem, status_code=status.HTTP_201_CREATED)
async def generate_song_post(
    payload: SongGenerateRequest,
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Generate a music post from a YouTube URL or song title using Gemini AI."""
    try:
        created = await asyncio.to_thread(
            service.create_post_from_song,
            payload.query.strip(),
            payload.custom_instructions,
        )
        log_storage.add(
            action="ai.generate_song",
            message=f'AI згенерував пост "{created.title}"',
            user=actor,
            level=LogLevel.SUCCESS,
            category=LogCategory.AI,
            post_id=created.id,
            details={"query": payload.query.strip()},
        )
        return created
    except ValueError as exc:
        log_storage.add(
            action="ai.generate_song_failed",
            message=f"Помилка AI-генерації треку: {exc}",
            user=actor,
            level=LogLevel.ERROR,
            category=LogCategory.AI,
            details={"query": payload.query.strip()},
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        log_storage.add(
            action="ai.generate_song_failed",
            message=f"Помилка AI-генерації треку: {exc}",
            user=actor,
            level=LogLevel.ERROR,
            category=LogCategory.AI,
            details={"query": payload.query.strip()},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to generate post from song: {exc}",
        ) from exc
    finally:
        free_memory()


@router.post("/generate/image", response_model=PostItem, status_code=status.HTTP_201_CREATED)
async def generate_image_post(
    file: UploadFile = File(...),
    custom_instructions: Optional[str] = Form(None),
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Analyze an uploaded image/cover and generate a post using Gemini AI."""
    filename = _sanitize_filename(file.filename or "image.jpg", default="image.jpg")
    if not is_image(filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Allowed: .jpg, .jpeg, .png, .webp",
        )

    suffix = Path(filename).suffix.lower() or ".jpg"
    temp_path: Optional[Path] = None
    try:
        content = await file.read()
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(content)
            temp_path = Path(tmp.name)

        created = await asyncio.to_thread(
            service.create_post_from_image,
            str(temp_path),
            custom_instructions,
        )

        # Keep the uploaded image attached to the generated post so it can be published with photo
        if content and len(content) <= MAX_IMAGE_SIZE_BYTES:
            media_dir = _get_media_dir(tg_service)
            media_dir.mkdir(parents=True, exist_ok=True)
            stored_name = f"{created.id}_img_{filename}"
            (media_dir / stored_name).write_bytes(content)
            created.metadata["image_filename"] = filename
            created.metadata["image_stored_name"] = stored_name
            created.metadata["image_size"] = len(content)
            created.metadata["image_content_type"] = file.content_type or "image/jpeg"
            created = service.storage.save(created)

        log_storage.add(
            action="ai.generate_image",
            message=f'AI згенерував пост із зображення "{created.title}"',
            user=actor,
            level=LogLevel.SUCCESS,
            category=LogCategory.AI,
            post_id=created.id,
            details={"filename": filename},
        )
        return created
    except ValueError as exc:
        log_storage.add(
            action="ai.generate_image_failed",
            message=f"Помилка AI-аналізу зображення: {exc}",
            user=actor,
            level=LogLevel.ERROR,
            category=LogCategory.AI,
            details={"filename": filename},
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        log_storage.add(
            action="ai.generate_image_failed",
            message=f"Помилка AI-аналізу зображення: {exc}",
            user=actor,
            level=LogLevel.ERROR,
            category=LogCategory.AI,
            details={"filename": filename},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to generate post from image: {exc}",
        ) from exc
    finally:
        if temp_path and temp_path.exists():
            try:
                os.remove(temp_path)
            except OSError:
                pass
        free_memory()


@router.get("/{post_id}", response_model=PostItem)
async def get_post(
    post_id: str,
    service: PostGeneratorService = Depends(get_post_service),
) -> PostItem:
    """Retrieve a single post by ID."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    return post


@router.patch("/{post_id}", response_model=PostItem)
async def update_post(
    post_id: str,
    payload: PostUpdateRequest,
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Update a post's title, content, status, or review notes."""
    updated = service.edit_post(
        post_id=post_id,
        new_content=payload.content,
        new_title=payload.title,
        new_hashtags=payload.hashtags,
        new_status=payload.status,
        review_notes=payload.review_notes,
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    log_storage.add(
        action="post.updated",
        message=f'Оновлено пост "{updated.title}" (статус: {updated.status.value})',
        user=actor,
        level=LogLevel.INFO,
        category=LogCategory.POST,
        post_id=updated.id,
        details={"status": updated.status.value},
    )
    return updated


@router.post("/{post_id}/approve", response_model=PostItem)
async def approve_post(
    post_id: str,
    payload: Optional[PostApproveRequest] = None,
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Approve a post (sets status to APPROVED)."""
    notes = payload.notes if payload else None
    updated = service.approve_post(post_id=post_id, notes=notes)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    log_storage.add(
        action="post.approved",
        message=f'Затверджено пост "{updated.title}"',
        user=actor,
        level=LogLevel.SUCCESS,
        category=LogCategory.POST,
        post_id=updated.id,
    )
    return updated


@router.post("/{post_id}/audio", response_model=PostItem)
async def upload_post_audio(
    post_id: str,
    file: UploadFile = File(...),
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Attach or replace an audio file on an existing post."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    original_filename = _sanitize_filename(file.filename or "track.mp3")
    if not is_audio(original_filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported audio format. Allowed: .mp3, .wav, .flac, .ogg, .m4a, .aac",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty.",
        )
    if len(content) > MAX_AUDIO_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Audio file exceeds Telegram's 50 MB limit.",
        )

    media_dir = _get_media_dir(tg_service)
    media_dir.mkdir(parents=True, exist_ok=True)

    # Remove old attached audio file if replacing
    _remove_post_audio_file(post, media_dir)

    stored_name = f"{post.id}_{original_filename}"
    dest_path = media_dir / stored_name
    dest_path.write_bytes(content)

    audio_title: Optional[str] = None
    audio_performer: Optional[str] = None
    if is_mp3(original_filename):
        audio_title, audio_performer = await asyncio.to_thread(extract_metadata, dest_path)

    post.metadata["audio_filename"] = original_filename
    post.metadata["audio_stored_name"] = stored_name
    post.metadata["audio_size"] = len(content)
    post.metadata["audio_content_type"] = file.content_type or "audio/mpeg"
    if audio_title:
        post.metadata["audio_title"] = audio_title
    else:
        post.metadata.pop("audio_title", None)
    if audio_performer:
        post.metadata["audio_performer"] = audio_performer
    else:
        post.metadata.pop("audio_performer", None)

    post.update_content()
    saved = service.storage.save(post)

    log_storage.add(
        action="audio.uploaded",
        message=f'Прикріплено аудіо "{original_filename}" до поста "{saved.title}"',
        user=actor,
        level=LogLevel.SUCCESS,
        category=LogCategory.AUDIO,
        post_id=saved.id,
        details={
            "audio_filename": original_filename,
            "audio_size": len(content),
            "audio_performer": audio_performer,
        },
    )
    return saved


@router.get("/{post_id}/audio")
async def get_post_audio(
    post_id: str,
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
) -> FileResponse:
    """Stream the attached audio file for preview playback in the web UI."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    audio_path = resolve_post_audio_path(post, media_dir=_get_media_dir(tg_service))
    if audio_path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file not found")

    return FileResponse(
        path=audio_path,
        media_type=str(post.metadata.get("audio_content_type") or "audio/mpeg"),
        filename=str(post.metadata.get("audio_filename") or audio_path.name),
    )


@router.delete("/{post_id}/audio", response_model=PostItem)
async def delete_post_audio(
    post_id: str,
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Detach and delete the audio file attached to a post."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    old_filename = post.metadata.get("audio_filename")
    _remove_post_audio_file(post, _get_media_dir(tg_service))
    for key in _AUDIO_META_KEYS:
        post.metadata.pop(key, None)

    post.update_content()
    saved = service.storage.save(post)

    log_storage.add(
        action="audio.deleted",
        message=f'Видалено аудіо "{old_filename or "file"}" із поста "{saved.title}"',
        user=actor,
        level=LogLevel.INFO,
        category=LogCategory.AUDIO,
        post_id=saved.id,
    )
    return saved


@router.post("/{post_id}/image", response_model=PostItem)
async def upload_post_image(
    post_id: str,
    file: UploadFile = File(...),
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Attach or replace a photo/image on an existing post."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    original_filename = _sanitize_filename(file.filename or "photo.jpg", default="photo.jpg")
    if not is_image(original_filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Allowed: .jpg, .jpeg, .png, .webp",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )
    if len(content) > MAX_IMAGE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image file exceeds Telegram's 10 MB photo limit.",
        )

    media_dir = _get_media_dir(tg_service)
    media_dir.mkdir(parents=True, exist_ok=True)

    _remove_post_image_file(post, media_dir)

    stored_name = f"{post.id}_img_{original_filename}"
    dest_path = media_dir / stored_name
    dest_path.write_bytes(content)

    post.metadata["image_filename"] = original_filename
    post.metadata["image_stored_name"] = stored_name
    post.metadata["image_size"] = len(content)
    post.metadata["image_content_type"] = file.content_type or "image/jpeg"

    post.update_content()
    saved = service.storage.save(post)

    log_storage.add(
        action="image.uploaded",
        message=f'Прикріплено фото "{original_filename}" до поста "{saved.title}"',
        user=actor,
        level=LogLevel.SUCCESS,
        category=LogCategory.POST,
        post_id=saved.id,
        details={
            "image_filename": original_filename,
            "image_size": len(content),
        },
    )
    return saved


@router.get("/{post_id}/image")
async def get_post_image(
    post_id: str,
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
) -> FileResponse:
    """Serve the attached photo for preview in the web UI."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    if not post.metadata.get("image_stored_name"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image file not found")

    image_path = resolve_post_image_path(post, media_dir=_get_media_dir(tg_service))
    if image_path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image file not found")

    return FileResponse(
        path=image_path,
        media_type=str(post.metadata.get("image_content_type") or "image/jpeg"),
        filename=str(post.metadata.get("image_filename") or image_path.name),
    )


@router.delete("/{post_id}/image", response_model=PostItem)
async def delete_post_image(
    post_id: str,
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Detach and delete the photo attached to a post."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    old_filename = post.metadata.get("image_filename")
    _remove_post_image_file(post, _get_media_dir(tg_service))
    for key in _IMAGE_META_KEYS:
        post.metadata.pop(key, None)

    post.update_content()
    saved = service.storage.save(post)

    log_storage.add(
        action="image.deleted",
        message=f'Видалено фото "{old_filename or "photo"}" із поста "{saved.title}"',
        user=actor,
        level=LogLevel.INFO,
        category=LogCategory.POST,
        post_id=saved.id,
    )
    return saved


@router.post("/{post_id}/publish", response_model=PostPublishResponse)
async def publish_post(
    post_id: str,
    payload: Optional[PostPublishRequest] = None,
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostPublishResponse:
    """Publish a post (with optional attached audio) to Telegram channel or manager."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    req = payload or PostPublishRequest()
    try:
        result = await tg_service.publish_post(
            post=post,
            target=req.target,
            chat_id=req.chat_id,
        )
    except ValueError as exc:
        log_storage.add(
            action="post.publish_failed",
            message=f'Помилка публікації "{post.title}": {exc}',
            user=actor,
            level=LogLevel.ERROR,
            category=LogCategory.TELEGRAM,
            post_id=post.id,
            details={"target": req.target},
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        log_storage.add(
            action="post.publish_failed",
            message=f'Не вдалося надіслати "{post.title}" у Telegram: {exc}',
            user=actor,
            level=LogLevel.ERROR,
            category=LogCategory.TELEGRAM,
            post_id=post.id,
            details={"target": req.target},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to send post to Telegram: {exc}",
        ) from exc

    message_ids = result.get("telegram_message_ids") or [result["telegram_message_id"]]
    has_image = bool(result.get("has_image", False))
    has_audio = bool(result.get("has_audio", False))

    if req.target == "channel":
        post.metadata["telegram_message_id"] = result["telegram_message_id"]
        post.metadata["telegram_message_ids"] = message_ids
        post.metadata["telegram_chat_id"] = result["chat_id"]
        post.update_content(new_status=PostStatus.PUBLISHED)
        post = service.storage.save(post)

    media_parts = []
    if has_image:
        media_parts.append("фото")
    if has_audio:
        media_parts.append("аудіо в наступному повідомленні")
    media_suffix = f" ({' + '.join(media_parts)})" if media_parts else ""

    if req.target == "channel":
        log_storage.add(
            action="post.published",
            message=f'Опубліковано пост "{post.title}"{media_suffix} у {result["chat_id"]}',
            user=actor,
            level=LogLevel.SUCCESS,
            category=LogCategory.TELEGRAM,
            post_id=post.id,
            details={
                "chat_id": result["chat_id"],
                "telegram_message_id": result["telegram_message_id"],
                "telegram_message_ids": message_ids,
                "has_image": has_image,
                "has_audio": has_audio,
            },
        )
    else:
        log_storage.add(
            action="post.sent_to_manager",
            message=f'Надіслано прев\'ю "{post.title}"{media_suffix} менеджеру ({result["chat_id"]})',
            user=actor,
            level=LogLevel.INFO,
            category=LogCategory.TELEGRAM,
            post_id=post.id,
            details={
                "chat_id": result["chat_id"],
                "telegram_message_id": result["telegram_message_id"],
                "telegram_message_ids": message_ids,
                "has_image": has_image,
                "has_audio": has_audio,
            },
        )

    return PostPublishResponse(
        message=f"Post sent to {result['chat_id']}",
        post=post,
        telegram_message_id=result["telegram_message_id"],
        telegram_message_ids=message_ids,
        chat_id=result["chat_id"],
        target=result["target"],
        has_image=has_image,
        has_audio=has_audio,
    )


@router.delete("/{post_id}", response_model=MessageResponse)
async def delete_post(
    post_id: str,
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> MessageResponse:
    """Delete a post by ID and clean up any attached media files."""
    existing = service.get_post(post_id)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    media_dir = _get_media_dir(tg_service)
    _remove_post_audio_file(existing, media_dir)
    _remove_post_image_file(existing, media_dir)
    service.delete_post(post_id)

    log_storage.add(
        action="post.deleted",
        message=f'Видалено пост "{existing.title}"',
        user=actor,
        level=LogLevel.WARNING,
        category=LogCategory.POST,
        post_id=post_id,
    )
    return MessageResponse(message="Post deleted", id=post_id)
