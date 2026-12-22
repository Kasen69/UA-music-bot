import asyncio
import os
import tempfile
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from api.dependencies import get_post_service, get_telegram_service
from api.schemas import (
    MessageResponse,
    PostApproveRequest,
    PostCreateRequest,
    PostPublishRequest,
    PostPublishResponse,
    PostUpdateRequest,
    SongGenerateRequest,
)
from shared.memory import free_memory
from shared.models import PostItem, PostStatus
from shared.services.music import is_image
from shared.services.post_generator import PostGeneratorService
from shared.services.telegram_service import TelegramService

router = APIRouter(prefix="/api/v1/posts", tags=["posts"])


@router.get("", response_model=List[PostItem])
async def list_posts(
    post_status: Optional[PostStatus] = Query(None, alias="status"),
    service: PostGeneratorService = Depends(get_post_service),
) -> List[PostItem]:
    """List all saved posts, optionally filtered by review status."""
    return service.get_all_posts(status=post_status)


@router.post("", response_model=PostItem, status_code=status.HTTP_201_CREATED)
async def create_post(
    payload: PostCreateRequest,
    service: PostGeneratorService = Depends(get_post_service),
) -> PostItem:
    """Create and persist a manual post."""
    return service.create_manual_post(
        title=payload.title,
        content=payload.content,
        hashtags=payload.hashtags,
        source_type=payload.source_type,
        source_ref=payload.source_ref,
        status=payload.status,
    )


@router.post("/generate/song", response_model=PostItem, status_code=status.HTTP_201_CREATED)
async def generate_song_post(
    payload: SongGenerateRequest,
    service: PostGeneratorService = Depends(get_post_service),
) -> PostItem:
    """Generate a music post from a YouTube URL or song title using Gemini AI."""
    try:
        return await asyncio.to_thread(
            service.create_post_from_song,
            payload.query.strip(),
            payload.custom_instructions,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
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
    service: PostGeneratorService = Depends(get_post_service),
) -> PostItem:
    """Analyze an uploaded image/cover and generate a post using Gemini AI."""
    filename = file.filename or "image.jpg"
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

        return await asyncio.to_thread(
            service.create_post_from_image,
            str(temp_path),
            custom_instructions,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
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
    service: PostGeneratorService = Depends(get_post_service),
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
    return updated


@router.post("/{post_id}/approve", response_model=PostItem)
async def approve_post(
    post_id: str,
    payload: Optional[PostApproveRequest] = None,
    service: PostGeneratorService = Depends(get_post_service),
) -> PostItem:
    """Approve a post (sets status to APPROVED)."""
    notes = payload.notes if payload else None
    updated = service.approve_post(post_id=post_id, notes=notes)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    return updated


@router.post("/{post_id}/publish", response_model=PostPublishResponse)
async def publish_post(
    post_id: str,
    payload: Optional[PostPublishRequest] = None,
    service: PostGeneratorService = Depends(get_post_service),
    tg_service: TelegramService = Depends(get_telegram_service),
) -> PostPublishResponse:
    """Publish a post to the configured Telegram channel or send a preview to the manager."""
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
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to send post to Telegram: {exc}",
        ) from exc

    if req.target == "channel":
        post.metadata["telegram_message_id"] = result["telegram_message_id"]
        post.metadata["telegram_chat_id"] = result["chat_id"]
        post.update_content(new_status=PostStatus.PUBLISHED)
        post = service.storage.save(post)

    return PostPublishResponse(
        message=f"Post sent to {result['chat_id']}",
        post=post,
        telegram_message_id=result["telegram_message_id"],
        chat_id=result["chat_id"],
        target=result["target"],
    )


@router.delete("/{post_id}", response_model=MessageResponse)
async def delete_post(
    post_id: str,
    service: PostGeneratorService = Depends(get_post_service),
) -> MessageResponse:
    """Delete a post by ID."""
    deleted = service.delete_post(post_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    return MessageResponse(message="Post deleted", id=post_id)
