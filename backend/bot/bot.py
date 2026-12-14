# backend/bot/bot.py
import asyncio
import logging
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from shared.config import BOT_TOKEN, check_bot_token
from bot.handlers.channel import router as channel_router
from bot.handlers.music import router as music_router
from bot.handlers.rules import router as rules_router
from bot.handlers.autobot import router as autobot_router
from bot.handlers.team import router as team_router


def create_dispatcher() -> Dispatcher:
    """Create and wire the Aiogram Dispatcher with all bot routers."""
    dp = Dispatcher()
    dp.include_routers(
        rules_router,
        channel_router,
        music_router,
        autobot_router,
        team_router,
    )
    return dp


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    check_bot_token()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
        ),
    )

    dp = create_dispatcher()

    logging.info("Бот запускається...")

    await dp.start_polling(
        bot,
        allowed_updates=dp.resolve_used_update_types(),
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
