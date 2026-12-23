import asyncio
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse

from api.dependencies import (
    get_actor,
    get_current_user,
    get_log_storage,
    get_post_service,
    get_telegram_service,
)
from api.schemas import (
    AutoPublishRunResponse,
    MessageResponse,
    PostApproveRequest,
    PostCreateRequest,
    PostPublishRequest,
    PostPublishResponse,
    PostUpdateRequest,
    SongGenerateRequest,
    TelegramSyncResponse,
)
from shared.config import (
    MAX_AUDIO_SIZE_BYTES,
    MAX_IMAGE_SIZE_BYTES,
    MAX_POST_IMAGES,
    MEDIA_DIR,
)
from shared.logs import LogStorage
from shared.memory import free_memory
from shared.models import LogCategory, LogLevel, PostItem, PostStatus
from shared.scheduler import run_due_auto_publish
from shared.services.music import is_audio, is_image
from shared.services.post_generator import PostGeneratorService
from shared.services.telegram_service import (
    TelegramService,
    get_post_images_meta,
    resolve_post_audio_path,
    resolve_post_image_path,
)

router = APIRouter(
    prefix="/api/v1/posts",
    tags=["posts"],
    dependencies=[Depends(get_current_user)],
)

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
    "images",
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


def _sync_images_metadata(post: PostItem, images_list: List[Dict[str, Any]]) -> None:
    """Persist normalized images list and keep legacy single-image keys in sync."""
    if images_list:
        post.metadata["images"] = images_list
        first = images_list[0]
        post.metadata["image_filename"] = first["filename"]
        post.metadata["image_stored_name"] = first["stored_name"]
        post.metadata["image_size"] = first["size"]
        post.metadata["image_content_type"] = first["content_type"]
    else:
        for key in _IMAGE_META_KEYS:
            post.metadata.pop(key, None)


def _remove_post_audio_file(post: PostItem, media_dir: Path) -> None:
    audio_path = resolve_post_audio_path(post, media_dir=media_dir)
    if audio_path and audio_path.exists():
        try:
            audio_path.unlink()
        except OSError:
            pass


def _remove_post_image_files(post: PostItem, media_dir: Path) -> None:
    for meta in get_post_images_meta(post):
        candidate = media_dir / Path(meta["stored_name"]).name
        if candidate.is_file():
            try:
                candidate.unlink()
            except OSError:
                pass


def _save_image_bytes(
    post_id: str,
    filename: str,
    content: bytes,
    content_type: Optional[str],
    media_dir: Path,
) -> Dict[str, Any]:
    media_dir.mkdir(parents=True, exist_ok=True)
    image_id = f"img_{uuid.uuid4().hex[:8]}"
    stored_name = f"{post_id}_{image_id}_{filename}"
    (media_dir / stored_name).write_bytes(content)
    return {
        "id": image_id,
        "filename": filename,
        "stored_name": stored_name,
        "size": len(content),
        "content_type": content_type or "image/jpeg",
    }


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


@router.post("/run-scheduled", response_model=AutoPublishRunResponse)
async def run_scheduled_auto_publish(
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> AutoPublishRunResponse:
    """Manually trigger a check for all due scheduled posts with auto_publish enabled."""
    published_ids = await run_due_auto_publish(
        post_service=service,
        tg_service=tg_service,
        log_storage=log_storage,
    )
    return AutoPublishRunResponse(
        published_count=len(published_ids),
        published_ids=published_ids,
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
        post_type=payload.post_type,
        scheduled_at=payload.scheduled_at,
        auto_publish=payload.auto_publish,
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
            saved_img = _save_image_bytes(
                post_id=created.id,
                filename=filename,
                content=content,
                content_type=file.content_type,
                media_dir=media_dir,
            )
            _sync_images_metadata(created, [saved_img])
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
        post_type=payload.post_type,
        scheduled_at=payload.scheduled_at,
        clear_schedule=payload.clear_schedule,
        auto_publish=payload.auto_publish,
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

    # Store original audio file untouched (do not override or alter its ID3 metadata)
    post.metadata["audio_filename"] = original_filename
    post.metadata["audio_stored_name"] = stored_name
    post.metadata["audio_size"] = len(content)
    post.metadata["audio_content_type"] = file.content_type or "audio/mpeg"
    post.metadata.pop("audio_title", None)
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


@router.post("/{post_id}/images", response_model=PostItem)
async def upload_post_images(
    post_id: str,
    files: List[UploadFile] = File(...),
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Attach one or multiple photos to a post (up to Telegram's 10-photo album limit)."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No image files were provided.",
        )

    existing_images = get_post_images_meta(post)
    if len(existing_images) + len(files) > MAX_POST_IMAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A post can have at most {MAX_POST_IMAGES} photos (Telegram album limit).",
        )

    validated: List[tuple[str, bytes, Optional[str]]] = []
    for upload in files:
        original_filename = _sanitize_filename(upload.filename or "photo.jpg", default="photo.jpg")
        if not is_image(original_filename):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Unsupported image format "{original_filename}". Allowed: .jpg, .jpeg, .png, .webp',
            )
        content = await upload.read()
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Uploaded image "{original_filename}" is empty.',
            )
        if len(content) > MAX_IMAGE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f'Image "{original_filename}" exceeds Telegram\'s 10 MB photo limit.',
            )
        validated.append((original_filename, content, upload.content_type))

    media_dir = _get_media_dir(tg_service)
    added_names: List[str] = []
    for original_filename, content, content_type in validated:
        saved_meta = _save_image_bytes(
            post_id=post.id,
            filename=original_filename,
            content=content,
            content_type=content_type,
            media_dir=media_dir,
        )
        existing_images.append(saved_meta)
        added_names.append(original_filename)

    _sync_images_metadata(post, existing_images)
    post.update_content()
    saved = service.storage.save(post)

    log_storage.add(
        action="images.uploaded",
        message=(
            f'Прикріплено {len(added_names)} фото до поста "{saved.title}" '
            f'(усього фото: {len(existing_images)})'
        ),
        user=actor,
        level=LogLevel.SUCCESS,
        category=LogCategory.POST,
        post_id=saved.id,
        details={"filenames": added_names, "total_images": len(existing_images)},
    )
    return saved


@router.get("/{post_id}/images/{image_id}")
async def get_post_image_by_id(
    post_id: str,
    image_id: str,
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
) -> FileResponse:
    """Serve a specific attached photo by its image ID."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    target_meta = next((m for m in get_post_images_meta(post) if m["id"] == image_id), None)
    if not target_meta:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")

    image_path = _get_media_dir(tg_service) / Path(target_meta["stored_name"]).name
    if not image_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image file not found")

    return FileResponse(
        path=image_path,
        media_type=target_meta["content_type"],
        filename=target_meta["filename"],
    )


@router.delete("/{post_id}/images/{image_id}", response_model=PostItem)
async def delete_post_image_by_id(
    post_id: str,
    image_id: str,
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Remove a single attached photo by its image ID."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    existing_images = get_post_images_meta(post)
    target_meta = next((m for m in existing_images if m["id"] == image_id), None)
    if not target_meta:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")

    image_path = _get_media_dir(tg_service) / Path(target_meta["stored_name"]).name
    if image_path.is_file():
        try:
            image_path.unlink()
        except OSError:
            pass

    remaining = [m for m in existing_images if m["id"] != image_id]
    _sync_images_metadata(post, remaining)
    post.update_content()
    saved = service.storage.save(post)

    log_storage.add(
        action="image.deleted",
        message=f'Видалено фото "{target_meta["filename"]}" із поста "{saved.title}"',
        user=actor,
        level=LogLevel.INFO,
        category=LogCategory.POST,
        post_id=saved.id,
        details={"remaining_images": len(remaining)},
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
    """Attach a single photo to a post (backward-compatible wrapper around multi-image upload)."""
    return await upload_post_images(
        post_id=post_id,
        files=[file],
        actor=actor,
        service=service,
        tg_service=tg_service,
        log_storage=log_storage,
    )


@router.get("/{post_id}/image")
async def get_post_image(
    post_id: str,
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
) -> FileResponse:
    """Serve the first attached photo for preview in the web UI."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    images_meta = get_post_images_meta(post)
    if not images_meta:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image file not found")

    image_path = resolve_post_image_path(post, media_dir=_get_media_dir(tg_service))
    if image_path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image file not found")

    first = images_meta[0]
    return FileResponse(
        path=image_path,
        media_type=first["content_type"],
        filename=first["filename"],
    )


@router.delete("/{post_id}/image", response_model=PostItem)
async def delete_post_image(
    post_id: str,
    actor: str = Depends(get_actor),
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> PostItem:
    """Detach and delete all photos attached to a post."""
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    old_count = len(get_post_images_meta(post))
    _remove_post_image_files(post, _get_media_dir(tg_service))
    _sync_images_metadata(post, [])

    post.update_content()
    saved = service.storage.save(post)

    log_storage.add(
        action="image.deleted",
        message=f'Видалено всі фото ({old_count}) із поста "{saved.title}"',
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
    image_count = int(result.get("image_count", 1 if has_image else 0))
    has_audio = bool(result.get("has_audio", False))

    if req.target == "channel":
        post.metadata["telegram_message_id"] = result["telegram_message_id"]
        post.metadata["telegram_message_ids"] = message_ids
        post.metadata["telegram_chat_id"] = result["chat_id"]
        post.update_content(new_status=PostStatus.PUBLISHED)
        post = service.storage.save(post)

    media_parts = []
    if image_count > 1:
        media_parts.append(f"альбом {image_count} фото")
    elif has_image:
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
                "image_count": image_count,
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
                "image_count": image_count,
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
        image_count=image_count,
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
    _remove_post_image_files(existing, media_dir)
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
