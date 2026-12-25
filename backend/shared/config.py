import os
from pathlib import Path
from dotenv import load_dotenv

# Directory structure (classic monorepo: UA Music/backend/)
BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
SHARED_DIR = BACKEND_DIR / "shared"

# Load .env from backend/ first, with fallback to monorepo root
if (BACKEND_DIR / ".env").exists():
    load_dotenv(BACKEND_DIR / ".env")
else:
    load_dotenv(ROOT_DIR / ".env")

# Telegram Bot settings
BOT_TOKEN = os.getenv("TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_BOT_TOKEN = BOT_TOKEN
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "")
DEFAULT_DONATE_URL = "https://send.monobank.ua/jar/4ySYVfn6QY"
DONATE_URL = os.getenv("DONATE_URL", DEFAULT_DONATE_URL).strip()

# Gemini AI settings
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Shared storage & database file paths
_custom_db = os.getenv("DB_PATH") or os.getenv("DATABASE_PATH")
DB_PATH = Path(_custom_db) if _custom_db else (SHARED_DIR / "data" / "ua_music.db")

_custom_storage = os.getenv("STORAGE_FILE")
STORAGE_FILE = Path(_custom_storage) if _custom_storage else (SHARED_DIR / "data" / "posts.json")

_custom_logs = os.getenv("LOGS_FILE")
LOGS_FILE = Path(_custom_logs) if _custom_logs else (SHARED_DIR / "data" / "logs.json")

_custom_media = os.getenv("MEDIA_DIR")
MEDIA_DIR = Path(_custom_media) if _custom_media else (SHARED_DIR / "data" / "media")
MAX_AUDIO_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB Telegram Bot API limit
MAX_IMAGE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB Telegram Bot API sendPhoto limit
MAX_POST_IMAGES = 10  # Telegram Bot API sendMediaGroup max album size

# Team Auth bootstrap defaults (used only when users table is empty)
DEFAULT_ADMIN_LOGIN = os.getenv("ADMIN_LOGIN", "admin")
DEFAULT_ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "uamusic2026")
DEFAULT_ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "@Kasen69")
SESSION_TTL_DAYS = int(os.getenv("SESSION_TTL_DAYS", "30"))

# Scheduled Auto-Publisher settings
ENABLE_AUTO_PUBLISH = os.getenv("ENABLE_AUTO_PUBLISH", "true").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
AUTO_PUBLISH_INTERVAL_SECONDS = max(10, int(os.getenv("AUTO_PUBLISH_INTERVAL_SECONDS", "30")))

# FastAPI settings
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
API_CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("API_CORS_ORIGINS", "*").split(",")
    if origin.strip()
]

# Team & community settings
TEAM_USERNAMES: list[str] = [
    "@zahar_uuu",
    "@d0c1161",
    "@one_pis34",
    "@Qi_Yan",
    "@Va_17ret",
    "@zaeratori",
    "@soda_2145",
    "@Wertreb",
    "@Kasen69",
]

_raw_manager_id = os.getenv("manager_id") or os.getenv("MANAGER_ID") or "879144294"
MANAGER_ID: int = int(_raw_manager_id)
ADMIN_IDS: set[int] = {MANAGER_ID}
COMMUNITY_CHAT_ID: int = -1004455018043
ANNOUNCEMENTS_THREAD_ID: int = 4


def check_bot_token() -> None:
    """Validate that a Telegram bot token is configured."""
    if not BOT_TOKEN:
        raise ValueError(
            "TOKEN (або TELEGRAM_BOT_TOKEN) не знайдено у змінних середовища чи у файлі backend/.env!"
        )
