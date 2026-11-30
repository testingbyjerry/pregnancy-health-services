import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, status

from app.core.config import Settings, get_settings
from app.schemas.health import HealthResponse

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Service Health Check",
    description=(
        "Returns current service status and identification metadata. "
        "Sensitive settings, database credentials, and internal stack details are omitted."
    ),
    tags=["Health"],
)
async def get_health(
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Execute non-sensitive operational health check."""
    logger.debug("Health check requested")
    return HealthResponse(
        status="healthy",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        timestamp=datetime.now(UTC),
    )
