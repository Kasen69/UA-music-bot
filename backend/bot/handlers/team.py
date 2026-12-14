from html import escape
from aiogram import Bot, F, Router
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from shared.config import ADMIN_IDS, ANNOUNCEMENTS_THREAD_ID, COMMUNITY_CHAT_ID, TEAM_USERNAMES
from bot.services.team_service import build_announcement_messages, get_team_mentions

router = Router(name="team")


def _has_access(user_id: int, username: str | None) -> bool:
    if user_id in ADMIN_IDS:
        return True
    if not username:
        return False
    allowed_usernames = {u.replace("@", "").strip().lower() for u in TEAM_USERNAMES}
    return username.lower() in allowed_usernames


@router.message(Command("all"), F.chat.type == "private")
async def announce_all_handler(message: Message, command: CommandObject, bot: Bot) -> None:
    if not message.from_user or not _has_access(message.from_user.id, message.from_user.username):
        return

    if not command.args or not command.args.strip():
        await message.answer(
            "Напиши текст після команди.\n"
            "Приклад: <code>/all сьогодні о 20:00 зідзвон по контенту</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    mentions = await get_team_mentions(bot, exclude_username=message.from_user.username)
    if not mentions:
        await message.answer("Не знайдено учасників команди для згадки.")
        return

    messages_to_send = build_announcement_messages(
        text=command.args.strip(),
        mentions=mentions,
        chunk_size=5,
    )

    try:
        for chunk_text in messages_to_send:
            await bot.send_message(
                chat_id=COMMUNITY_CHAT_ID,
                message_thread_id=ANNOUNCEMENTS_THREAD_ID,
                text=chunk_text,
                parse_mode=ParseMode.HTML,
            )
    except TelegramAPIError as e:
        await message.answer(
            f"❌ Помилка під час відправки в спільноту:\n<code>{escape(e.message)}</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    await message.answer(f"✅ Оголошення надіслано в #Оголошення (згадано: {len(mentions)}).")