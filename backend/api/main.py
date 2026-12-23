import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.dependencies import get_log_storage, get_post_service, get_telegram_service
from api.routes.auth import router as auth_router
from api.routes.health import router as health_router
from api.routes.logs import router as logs_router
from api.routes.posts import router as posts_router
from api.routes.telegram import router as telegram_router
from shared.config import (
    API_CORS_ORIGINS,
    API_HOST,
    API_PORT,
    AUTO_PUBLISH_INTERVAL_SECONDS,
    ENABLE_AUTO_PUBLISH,
)
from shared.scheduler import run_due_auto_publish

logger = logging.getLogger(__name__)


def create_app(enable_scheduler: bool = ENABLE_AUTO_PUBLISH) -> FastAPI:
    """Create and configure the FastAPI application."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        task: asyncio.Task | None = None

        async def _scheduler_loop():
            logger.info(
                "Auto-publish scheduler started (interval=%ss).",
                AUTO_PUBLISH_INTERVAL_SECONDS,
            )
            while True:
                try:
                    await run_due_auto_publish(
                        post_service=get_post_service(),
                        tg_service=get_telegram_service(),
                        log_storage=get_log_storage(),
                    )
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.exception("Unhandled error in auto-publish loop")
                await asyncio.sleep(AUTO_PUBLISH_INTERVAL_SECONDS)

        if enable_scheduler:
            task = asyncio.create_task(_scheduler_loop())

        try:
            yield
        finally:
            if task is not None:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    application = FastAPI(
        title="UA Music API",
        description="REST API for UA Music post management and Gemini AI content generation.",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=API_CORS_ORIGINS,
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(logs_router)
    application.include_router(posts_router)
    application.include_router(telegram_router)

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api.main:app", host=API_HOST, port=API_PORT, reload=True)
