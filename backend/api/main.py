import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes.auth import router as auth_router
from api.routes.health import router as health_router
from api.routes.logs import router as logs_router
from api.routes.posts import router as posts_router
from api.routes.telegram import router as telegram_router
from shared.config import API_CORS_ORIGINS, API_HOST, API_PORT


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(
        title="UA Music API",
        description="REST API for UA Music post management and Gemini AI content generation.",
        version="1.0.0",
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
