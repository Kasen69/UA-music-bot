import html
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import FSInputFile

from shared.config import BOT_TOKEN, CHANNEL_USERNAME, MANAGER_ID, MEDIA_DIR
from shared.models import PostItem

logger = logging.getLogger(__name__)

TELEGRAM_CAPTION_LIMIT = 1024

_DELETED_MESSAGE_MARKERS = (
    "message to edit not found",
    "message not found",
    "message_id_invalid",
    "message to forward not found",
)

_EXISTING_MESSAGE_MARKERS = (
    "message is not modified",
    "message can't be edited",
)


def format_post_html(post: PostItem) -> str:
    """Format a PostItem as clean HTML for Telegram messages."""
    title = html.escape(post.title.strip())
    content = html.escape(post.content.strip())
    tags = " ".join(f"#{t.lstrip('#')}" for t in post.hashtags if t.strip())

    parts = [f"<b>{title}</b>", content]
    if tags:
        parts.append(html.escape(tags))
    return "\n\n".join(parts)


def format_post_plain_length(post: PostItem) -> int:
    """Estimate visible text length (without HTML tags) for Telegram caption limit checks."""
    title = post.title.strip()
    content = post.content.strip()
    tags = " ".join(f"#{t.lstrip('#')}" for t in post.hashtags if t.strip())

    parts = [title, content]
    if tags:
        parts.append(tags)
    return len("\n\n".join(parts))


def resolve_post_audio_path(post: PostItem, media_dir: Optional[Path] = None) -> Optional[Path]:
    """Resolve the on-disk path for a post's attached audio file, if present."""
    base_dir = Path(media_dir) if media_dir is not None else MEDIA_DIR
    stored_name = post.metadata.get("audio_stored_name")
    if isinstance(stored_name, str) and stored_name.strip():
        candidate = base_dir / Path(stored_name).name
        if candidate.is_file():
            return candidate

    raw_path = post.metadata.get("audio_path")
    if isinstance(raw_path, str) and raw_path.strip():
        candidate = Path(raw_path)
        if candidate.is_file():
            return candidate

    return None


def resolve_post_image_path(post: PostItem, media_dir: Optional[Path] = None) -> Optional[Path]:
    """Resolve the on-disk path for a post's attached photo/image file, if present."""
    base_dir = Path(media_dir) if media_dir is not None else MEDIA_DIR
    stored_name = post.metadata.get("image_stored_name")
    if isinstance(stored_name, str) and stored_name.strip():
        candidate = base_dir / Path(stored_name).name
        if candidate.is_file():
            return candidate

    raw_path = post.metadata.get("image_path")
    if isinstance(raw_path, str) and raw_path.strip():
        candidate = Path(raw_path)
        if candidate.is_file():
            return candidate

    return None


def _normalize_chat_id(raw_chat_id: Union[str, int]) -> Union[str, int]:
    raw = str(raw_chat_id).strip()
    if raw.lstrip("-").isdigit():
        return int(raw)
    return raw if raw.startswith("@") else f"@{raw}"


class TelegramService:
    """Handles Telegram Bot API operations from the web API."""

    def __init__(
        self,
        bot_token: Optional[str] = None,
        channel_username: Optional[str] = None,
        manager_id: Optional[int] = None,
        media_dir: Optional[Path] = None,
    ):
        self.bot_token = bot_token if bot_token is not None else BOT_TOKEN
        self.channel_username = (
            channel_username if channel_username is not None else CHANNEL_USERNAME
        )
        self.manager_id = manager_id if manager_id is not None else MANAGER_ID
        self.media_dir = Path(media_dir) if media_dir is not None else MEDIA_DIR

    def _resolve_chat_id(
        self,
        target: str,
        custom_chat_id: Optional[Union[str, int]] = None,
    ) -> Union[str, int]:
        if custom_chat_id is not None and str(custom_chat_id).strip():
            return _normalize_chat_id(custom_chat_id)

        if target == "manager":
            if not self.manager_id:
                raise ValueError("MANAGER_ID is not configured in backend/.env")
            return self.manager_id

        if target == "channel":
            if not self.channel_username:
                raise ValueError("CHANNEL_USERNAME is not configured in backend/.env")
            return _normalize_chat_id(self.channel_username)

        raise ValueError(f"Unsupported publish target: {target}")

    async def get_status(self) -> Dict[str, Any]:
        """Check Telegram bot configuration and live connection via getMe."""
        channel_display = (
            f"@{self.channel_username.lstrip('@')}" if self.channel_username else ""
        )
        base: Dict[str, Any] = {
            "bot_configured": bool(self.bot_token),
            "channel_username": channel_display,
            "manager_id": self.manager_id,
            "connected": False,
            "bot_username": None,
            "bot_name": None,
            "error": None,
        }
        if not self.bot_token:
            base["error"] = "TOKEN is not configured"
            return base

        bot = Bot(token=self.bot_token)
        try:
            me = await bot.get_me()
            base["connected"] = True
            base["bot_username"] = f"@{me.username}" if me.username else None
            base["bot_name"] = me.full_name
        except Exception as exc:
            base["error"] = str(exc)
        finally:
            await bot.session.close()

        return base

    async def publish_post(
        self,
        post: PostItem,
        target: str = "channel",
        chat_id: Optional[Union[str, int]] = None,
    ) -> Dict[str, Any]:
        """
        Publish a post to Telegram:
        - If a photo is attached, send photo + text together (if text <= 1024 chars,
          otherwise photo followed by text).
        - If no photo is attached, send the text message.
        - If a music/audio file is attached, ALWAYS send it in the next message.
        """
        if not self.bot_token:
            raise ValueError("Telegram bot TOKEN is not configured in backend/.env")

        dest = self._resolve_chat_id(target=target, custom_chat_id=chat_id)
        text = format_post_html(post)

        # Validate attached image (only fail if image_stored_name was explicitly uploaded and vanished)
        has_stored_image = bool(post.metadata.get("image_stored_name"))
        image_path = resolve_post_image_path(post, media_dir=self.media_dir)
        if has_stored_image and image_path is None:
            raise ValueError(
                "Attached photo file was not found on disk. Please re-upload it before publishing."
            )
        # Only use image_path if it came from our managed upload (image_stored_name) or exists on disk
        if not has_stored_image:
            image_path = None

        has_audio_meta = bool(
            post.metadata.get("audio_stored_name") or post.metadata.get("audio_path")
        )
        audio_path = resolve_post_audio_path(post, media_dir=self.media_dir)
        if has_audio_meta and audio_path is None:
            raise ValueError(
                "Attached audio file was not found on disk. Please re-upload it before publishing."
            )

        message_ids: List[int] = []
        bot = Bot(token=self.bot_token)
        try:
            # 1. Main post message: photo + text (or text only)
            if image_path is not None:
                image_filename = str(post.metadata.get("image_filename") or image_path.name)
                photo_file = FSInputFile(image_path, filename=image_filename)

                if format_post_plain_length(post) <= TELEGRAM_CAPTION_LIMIT:
                    photo_msg = await bot.send_photo(
                        chat_id=dest,
                        photo=photo_file,
                        caption=text,
                        parse_mode=ParseMode.HTML,
                    )
                    message_ids.append(photo_msg.message_id)
                else:
                    # Caption exceeds Telegram's 1024-char limit: send photo, then full text
                    photo_msg = await bot.send_photo(
                        chat_id=dest,
                        photo=photo_file,
                    )
                    text_msg = await bot.send_message(
                        chat_id=dest,
                        text=text,
                        parse_mode=ParseMode.HTML,
                    )
                    message_ids.extend([photo_msg.message_id, text_msg.message_id])
            else:
                text_msg = await bot.send_message(
                    chat_id=dest,
                    text=text,
                    parse_mode=ParseMode.HTML,
                )
                message_ids.append(text_msg.message_id)

            # 2. Music/audio file is ALWAYS sent in the next message
            if audio_path is not None:
                audio_filename = str(post.metadata.get("audio_filename") or audio_path.name)
                audio_title = post.metadata.get("audio_title") or post.title
                audio_performer = post.metadata.get("audio_performer") or None
                audio_file = FSInputFile(audio_path, filename=audio_filename)

                audio_msg = await bot.send_audio(
                    chat_id=dest,
                    audio=audio_file,
                    title=str(audio_title) if audio_title else None,
                    performer=str(audio_performer) if audio_performer else None,
                )
                message_ids.append(audio_msg.message_id)

            return {
                "telegram_message_id": message_ids[0],
                "telegram_message_ids": message_ids,
                "chat_id": str(dest),
                "target": target,
                "has_image": image_path is not None,
                "has_audio": audio_path is not None,
            }
        finally:
            await bot.session.close()

    async def _probe_single_message(
        self,
        bot: Bot,
        chat_id: Union[str, int],
        message_id: int,
    ) -> Optional[bool]:
        """
        Silently check if a Telegram message still exists using edit_message_reply_markup.

        Returns:
            True  - message still exists
            False - Telegram confirmed the message was deleted / not found
            None  - inconclusive (network error, permission error, etc.)
        """
        try:
            await bot.edit_message_reply_markup(
                chat_id=chat_id,
                message_id=message_id,
                reply_markup=None,
            )
            return True
        except TelegramBadRequest as exc:
            err_text = str(exc).lower()
            if any(marker in err_text for marker in _EXISTING_MESSAGE_MARKERS):
                return True
            if any(marker in err_text for marker in _DELETED_MESSAGE_MARKERS):
                return False
            logger.warning(
                "Inconclusive Telegram BadRequest while probing %s/%s: %s",
                chat_id,
                message_id,
                exc,
            )
            return None
        except Exception as exc:
            logger.warning(
                "Error while probing Telegram message %s/%s: %s",
                chat_id,
                message_id,
                exc,
            )
            return None

    async def check_posts_exist(
        self,
        posts: List[PostItem],
    ) -> Dict[str, Optional[bool]]:
        """
        Check which published posts still exist in Telegram.

        Returns a dict mapping post_id -> True (exists), False (deleted), or None (unknown/error).
        """
        results: Dict[str, Optional[bool]] = {}
        if not self.bot_token or not posts:
            return results

        bot = Bot(token=self.bot_token)
        try:
            for post in posts:
                raw_chat = post.metadata.get("telegram_chat_id")
                raw_ids = post.metadata.get("telegram_message_ids")
                raw_single_id = post.metadata.get("telegram_message_id")

                message_ids: List[int] = []
                if isinstance(raw_ids, list):
                    for mid in raw_ids:
                        try:
                            message_ids.append(int(mid))
                        except (TypeError, ValueError):
                            continue
                if not message_ids and raw_single_id is not None:
                    try:
                        message_ids.append(int(raw_single_id))
                    except (TypeError, ValueError):
                        pass

                if not raw_chat or not message_ids:
                    results[post.id] = None
                    continue

                chat_id = _normalize_chat_id(raw_chat)
                probes: List[Optional[bool]] = []
                for mid in message_ids:
                    probes.append(await self._probe_single_message(bot, chat_id, mid))

                if probes[0] is False or all(p is False for p in probes):
                    results[post.id] = False
                elif any(p is True for p in probes):
                    results[post.id] = True
                else:
                    results[post.id] = None
        finally:
            await bot.session.close()

        return results
