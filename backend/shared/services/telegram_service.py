import html
from typing import Any, Dict, Optional, Union

from aiogram import Bot
from aiogram.enums import ParseMode

from shared.config import BOT_TOKEN, CHANNEL_USERNAME, MANAGER_ID
from shared.models import PostItem


def format_post_html(post: PostItem) -> str:
    """Format a PostItem as clean HTML for Telegram messages."""
    title = html.escape(post.title.strip())
    content = html.escape(post.content.strip())
    tags = " ".join(f"#{t.lstrip('#')}" for t in post.hashtags if t.strip())

    parts = [f"<b>{title}</b>", content]
    if tags:
        parts.append(html.escape(tags))
    return "\n\n".join(parts)


class TelegramService:
    """Handles Telegram Bot API operations from the web API."""

    def __init__(
        self,
        bot_token: Optional[str] = None,
        channel_username: Optional[str] = None,
        manager_id: Optional[int] = None,
    ):
        self.bot_token = bot_token if bot_token is not None else BOT_TOKEN
        self.channel_username = (
            channel_username if channel_username is not None else CHANNEL_USERNAME
        )
        self.manager_id = manager_id if manager_id is not None else MANAGER_ID

    def _resolve_chat_id(
        self,
        target: str,
        custom_chat_id: Optional[Union[str, int]] = None,
    ) -> Union[str, int]:
        if custom_chat_id is not None and str(custom_chat_id).strip():
            raw = str(custom_chat_id).strip()
            return int(raw) if raw.lstrip("-").isdigit() else raw

        if target == "manager":
            if not self.manager_id:
                raise ValueError("MANAGER_ID is not configured in backend/.env")
            return self.manager_id

        if target == "channel":
            if not self.channel_username:
                raise ValueError("CHANNEL_USERNAME is not configured in backend/.env")
            username = self.channel_username.strip()
            if username.lstrip("-").isdigit():
                return int(username)
            return username if username.startswith("@") else f"@{username}"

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
        """Send a formatted post to the Telegram channel or manager."""
        if not self.bot_token:
            raise ValueError("Telegram bot TOKEN is not configured in backend/.env")

        dest = self._resolve_chat_id(target=target, custom_chat_id=chat_id)
        text = format_post_html(post)

        bot = Bot(token=self.bot_token)
        try:
            sent = await bot.send_message(
                chat_id=dest,
                text=text,
                parse_mode=ParseMode.HTML,
            )
            return {
                "telegram_message_id": sent.message_id,
                "chat_id": str(dest),
                "target": target,
            }
        finally:
            await bot.session.close()
