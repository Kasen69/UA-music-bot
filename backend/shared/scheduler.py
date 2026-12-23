"""Background auto-publisher for scheduled APPROVED posts."""

import logging
from datetime import datetime, timezone
from typing import List

from shared.logs import LogStorage
from shared.models import LogCategory, LogLevel, PostStatus
from shared.services.post_generator import PostGeneratorService
from shared.services.telegram_service import TelegramService

logger = logging.getLogger(__name__)


async def run_due_auto_publish(
    post_service: PostGeneratorService,
    tg_service: TelegramService,
    log_storage: LogStorage,
) -> List[str]:
    """
    Publish all APPROVED posts with auto_publish=True whose scheduled_at <= now (UTC).

    Returns list of post IDs that were published in this pass.
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    due_posts = post_service.storage.get_due_for_auto_publish(now_iso)
    if not due_posts:
        return []

    published_ids: List[str] = []
    for post in due_posts:
        try:
            result = await tg_service.publish_post(post=post, target="channel")
            message_ids = result.get("telegram_message_ids") or [result["telegram_message_id"]]
            has_image = bool(result.get("has_image", False))
            image_count = int(result.get("image_count", 1 if has_image else 0))
            has_audio = bool(result.get("has_audio", False))

            post.metadata["telegram_message_id"] = result["telegram_message_id"]
            post.metadata["telegram_message_ids"] = message_ids
            post.metadata["telegram_chat_id"] = result["chat_id"]
            post.metadata.pop("last_auto_publish_error", None)
            post.update_content(new_status=PostStatus.PUBLISHED, auto_publish=False)
            post_service.storage.save(post)
            published_ids.append(post.id)

            media_parts = []
            if image_count > 1:
                media_parts.append(f"альбом {image_count} фото")
            elif has_image:
                media_parts.append("фото")
            if has_audio:
                media_parts.append("аудіо в наступному повідомленні")
            media_suffix = f" ({' + '.join(media_parts)})" if media_parts else ""

            log_storage.add(
                action="scheduler.auto_published",
                message=f'Автопублікація поста "{post.title}"{media_suffix} у {result["chat_id"]}',
                user="Auto-Publisher",
                level=LogLevel.SUCCESS,
                category=LogCategory.TELEGRAM,
                post_id=post.id,
                details={
                    "scheduled_at": post.scheduled_at,
                    "chat_id": result["chat_id"],
                    "telegram_message_ids": message_ids,
                },
            )
        except Exception as exc:
            logger.exception("Auto-publish failed for post %s", post.id)
            post.metadata["last_auto_publish_error"] = str(exc)
            post.update_content(auto_publish=False)
            post_service.storage.save(post)

            log_storage.add(
                action="scheduler.auto_publish_failed",
                message=f'Помилка автопублікації "{post.title}": {exc}',
                user="Auto-Publisher",
                level=LogLevel.ERROR,
                category=LogCategory.TELEGRAM,
                post_id=post.id,
                details={"scheduled_at": post.scheduled_at},
            )

    return published_ids
