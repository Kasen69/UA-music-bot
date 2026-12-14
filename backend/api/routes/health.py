"""Healthcheck and root endpoints."""

from fastapi import APIRouter

from api.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/", response_model=HealthResponse)
async def root() -> HealthResponse:
    """Root API status endpoint."""
    return HealthResponse(status="ok", service="ua-music-api", version="1.0.0")


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Container healthcheck endpoint."""
    return HealthResponse(status="ok", service="ua-music-api", version="1.0.0")
