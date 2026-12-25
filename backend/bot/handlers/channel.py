import html
import logging
from typing import Optional

from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.types import LinkPreviewOptions, Message

from shared.config import CHANNEL_USERNAME, DONATE_URL
from shared.services.music import is_mp3


logger = logging.getLogger(__name__)
router = Router(name="channel")

_SOCIAL_LINKS_BLOCK = (
    "📲 <b>Наші майданчики:</b>\n\n"
    "✈️ <b>Telegram спільнота:</b>\n"
    "• https://t.me/+JAAlAoGKmStiYWUy\n"
    "🎬 <b>TikTok:</b>\n"
    "• https://www.tiktok.com/@ua_mussicc/\n"
    "▶️ <b>YouTube:</b>\n"
    "• https://www.youtube.com/@uaoldmusic\n"
    "📸 <b>Instagram:</b>\n"
    "• https://www.instagram.com/uamussicc/\n\n"
)

_CLOSING_BLOCK = (
    "🖤 <b>Підтримуй українську музику — відкривай нове "
    "та ділися тим, що зачепило.</b>\n"
    "<i>Починаємо з музики — будуємо спільноту.</i>"
)


def build_comment_text(donate_url: Optional[str] = None) -> str:
    """Build channel auto-comment text with optional Monobank support block."""
    raw_url = DONATE_URL if donate_url is None else donate_url
    url = raw_url.strip()

    support_block = ""
    if url:
        support_block = (
            "☕ <b>Підтримати проєкт:</b>\n"
            f"• {html.escape(url)}\n\n"
        )

    return f"{_SOCIAL_LINKS_BLOCK}{support_block}{_CLOSING_BLOCK}"


COMMENT_TEXT = build_comment_text()


def is_music_post(message: Message) -> bool:
    if message.audio:
        return True

    document = message.document

    if document:
        filename = document.file_name or ""
        mime_type = (document.mime_type or "").lower()

        return (
            is_mp3(filename)
            or mime_type.startswith("audio/")
        )

    return False


@router.message(F.is_automatic_forward == True)
async def comment_music_post(message: Message):
    # Отримуємо канал, з якого пост потрапив
    # до прив'язаної групи обговорення.
    channel = message.sender_chat

    if not channel:
        return

    username = (channel.username or "").lower()
    target = CHANNEL_USERNAME.lstrip("@").lower()

    if username != target:
        return

    # Пишемо лише під музичними файлами.
    if not is_music_post(message):
        return

    try:
        # Відповідь на пересланий пост у групі
        # з'явиться в коментарях до поста каналу.
        await message.reply(
            text=build_comment_text(),
            parse_mode=ParseMode.HTML,
            link_preview_options=LinkPreviewOptions(
                is_disabled=True,
            ),
        )

    except Exception:
        logger.exception(
            "Не вдалося додати коментар під музикою: %s",
            message.message_id,
        )
