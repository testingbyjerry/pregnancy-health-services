import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.escalation import EscalationsListResponse
from app.services.escalation_service import EscalationService

router = APIRouter(prefix="/escalations", tags=["Escalations"])
logger = logging.getLogger(__name__)


@router.get(
    "",
    response_model=EscalationsListResponse,
    status_code=status.HTTP_200_OK,
    summary="List Clinical Triage Escalations",
    description=(
        "Retrieves a paginated list of clinical triage escalations requiring human review. "
        "Defaults to returning unresolved ('open') escalations ordered chronologically with newest cases first."
    ),
    responses={
        200: {"description": "Paginated collection of escalation cases."},
        400: {"description": "Invalid pagination or query filtering parameters."},
    },
)
def list_escalations(
    status_filter: str | None = Query(
        default="open",
        alias="status",
        description="Filter by case status: 'open', 'in_review', 'resolved', or null for all.",
    ),
    severity: str | None = Query(
        default=None,
        description="Filter by severity level: 'critical', 'high', 'moderate', or 'low'.",
    ),
    page: int = Query(
        default=1,
        ge=1,
        description="1-based page index.",
    ),
    page_size: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Number of records to return per page.",
    ),
    db: Session = Depends(get_db),
) -> EscalationsListResponse:
    """Retrieve paginated open or historical clinical escalation cases."""
    try:
        # If user explicitly requests status="all", pass None to fetch across all statuses
        norm_status = None if status_filter and status_filter.lower() == "all" else status_filter
        return EscalationService.get_escalations(
            status=norm_status,
            severity=severity,
            page=page,
            page_size=page_size,
            db=db,
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        ) from val_err
