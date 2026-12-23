from fastapi import APIRouter, Depends

from api.dependencies import get_current_user, get_telegram_service
from api.schemas import TelegramStatusResponse
from shared.services.telegram_service import TelegramService

router = APIRouter(
    prefix="/api/v1/telegram",
    tags=["telegram"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/status", response_model=TelegramStatusResponse)
async def telegram_status(
    tg_service: TelegramService = Depends(get_telegram_service),
) -> TelegramStatusResponse:
    """Check Telegram bot connection, channel username, and manager ID."""
    data = await tg_service.get_status()
    return TelegramStatusResponse(**data)
