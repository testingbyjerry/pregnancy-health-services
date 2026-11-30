import logging
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.db.exceptions import EntityNotFoundError
from app.db.session import get_db
from app.integrations.fhir.exceptions import (
    FHIRConnectionError,
    FHIRError,
    FHIRNotFoundError,
    FHIRTimeoutError,
)
from app.schemas.patient_summary import PatientSummaryResponse
from app.schemas.patient_trends import PatientTrendsResponse
from app.services.fhir_sync_service import FHIRSyncService, SyncResult
from app.services.patient_service import PatientService

router = APIRouter(prefix="/patients", tags=["Patients"])
logger = logging.getLogger(__name__)


@router.get(
    "/{patient_id}/summary",
    response_model=PatientSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Patient Clinical Summary",
    description=(
        "Returns aggregated demographics, latest vital observations, recent blood pressure readings, "
        "latest weight, and active clinical conditions for the specified internal patient ID."
    ),
    responses={
        404: {"description": "Patient record was not found in the local database."},
    },
)
def get_patient_summary(
    patient_id: int = Path(..., description="Internal system patient ID", ge=1),
    db: Session = Depends(get_db),
) -> PatientSummaryResponse:
    """Retrieve summarized clinical profile for a patient."""
    try:
        return PatientService.get_patient_summary(patient_id=patient_id, db=db)
    except EntityNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID {patient_id} was not found.",
        ) from exc


@router.get(
    "/{patient_id}/trends",
    response_model=PatientTrendsResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Patient Historical Trends",
    description=(
        "Returns chronological historical measurements for charting visualizations. "
        "Supports 'bp' (Blood Pressure systolic/diastolic) and 'weight' trend types with optional date filtering."
    ),
    responses={
        400: {"description": "Invalid trend type or invalid date range specification."},
        404: {"description": "Patient record was not found."},
    },
)
def get_patient_trends(
    patient_id: int = Path(..., description="Internal system patient ID", ge=1),
    type: Literal["bp", "weight"] = Query(
        ...,
        description="Type of clinical metric trend to retrieve: 'bp' or 'weight'.",
    ),
    start_date: date | None = Query(
        default=None,
        description="Filter readings recorded on or after this date (YYYY-MM-DD).",
    ),
    end_date: date | None = Query(
        default=None,
        description="Filter readings recorded on or before this date (YYYY-MM-DD).",
    ),
    limit: int = Query(
        default=50,
        ge=1,
        le=200,
        description="Maximum number of historical readings to return.",
    ),
    db: Session = Depends(get_db),
) -> PatientTrendsResponse:
    """Retrieve chronological vital readings for visual trend plotting."""
    try:
        return PatientService.get_patient_trends(
            patient_id=patient_id,
            trend_type=type,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
            db=db,
        )
    except EntityNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID {patient_id} was not found.",
        ) from exc
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        ) from val_err


@router.post(
    "/sync/{patient_fhir_id}",
    response_model=dict,
    status_code=status.HTTP_200_OK,
    summary="Synchronize Patient Data from FHIR",
    description=(
        "Pulls the Patient, Observation, and Condition resources from the external FHIR server "
        "for the specified FHIR ID, transforms them, and idempotently upserts them to the local database."
    ),
    responses={
        404: {"description": "FHIR Patient resource not found on remote server."},
        502: {"description": "Remote FHIR server connection failure or bad response."},
        504: {"description": "Remote FHIR request timed out."},
    },
)
async def sync_patient_from_fhir(
    patient_fhir_id: str = Path(..., description="External FHIR patient identifier"),
    db: Session = Depends(get_db),
) -> dict:
    """Trigger synchronous FHIR ingestion workflow for a patient."""
    sync_service = FHIRSyncService()
    try:
        result: SyncResult = await sync_service.sync_patient(
            patient_fhir_id=patient_fhir_id,
            db=db,
        )
        return {
            "status": "success",
            "patient_id": result.patient_id,
            "patient_fhir_id": result.patient_fhir_id,
            "patient_created": result.patient_created,
            "observations_synced": result.observations_synced,
            "conditions_synced": result.conditions_synced,
            "errors": result.errors,
        }
    except FHIRNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"FHIR resource not found: {exc}",
        ) from exc
    except FHIRTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="FHIR server request timed out.",
        ) from exc
    except (FHIRConnectionError, FHIRError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Error communicating with FHIR service: {exc.message}",
        ) from exc
