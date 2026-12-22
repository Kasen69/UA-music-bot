from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from api.dependencies import get_actor, get_log_storage
from api.schemas import LogClearResponse
from shared.logs import LogStorage
from shared.models import LogCategory, LogEntry, LogLevel

router = APIRouter(prefix="/api/v1/logs", tags=["logs"])


@router.get("", response_model=List[LogEntry])
async def list_logs(
    level: Optional[LogLevel] = Query(None),
    category: Optional[LogCategory] = Query(None),
    user: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=500),
    log_storage: LogStorage = Depends(get_log_storage),
) -> List[LogEntry]:
    """Return activity logs filtered by level, category, user, or search query."""
    return log_storage.get_all(
        level=level,
        category=category,
        user=user,
        search=search,
        limit=limit,
    )


@router.delete("", response_model=LogClearResponse)
async def clear_logs(
    actor: str = Depends(get_actor),
    log_storage: LogStorage = Depends(get_log_storage),
) -> LogClearResponse:
    """Clear all stored activity logs."""
    cleared = log_storage.clear()
    log_storage.add(
        action="logs.cleared",
        message=f"Очищено історію логів ({cleared} записів)",
        user=actor,
        level=LogLevel.INFO,
        category=LogCategory.SYSTEM,
        details={"cleared": cleared},
    )
    return LogClearResponse(message="Logs cleared", cleared=cleared)
