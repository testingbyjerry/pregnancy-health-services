import logging
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.exceptions import EntityNotFoundError
from app.integrations.fhir.constants import (
    LOINC_BP_CODES,
    LOINC_WEIGHT_CODES,
)
from app.models.observation import Observation
from app.repositories.condition import ConditionRepository
from app.repositories.observation import ObservationRepository
from app.repositories.patient import PatientRepository
from app.schemas.condition import ConditionItem
from app.schemas.observation import ObservationItem
from app.schemas.patient import PatientDemographics
from app.schemas.patient_summary import (
    BloodPressureReading,
    PatientSummaryResponse,
    WeightReading,
)
from app.schemas.patient_trends import (
    BPTrendPoint,
    PatientTrendsResponse,
    WeightTrendPoint,
)

logger = logging.getLogger(__name__)


class PatientService:
    """Business service orchestrating patient clinical summaries and historical trends."""

    @staticmethod
    def get_patient_summary(patient_id: int, db: Session) -> PatientSummaryResponse:
        """Compose an aggregated clinical summary for the given patient ID."""
        patient_repo = PatientRepository(session=db)
        observation_repo = ObservationRepository(session=db)
        condition_repo = ConditionRepository(session=db)

        patient = patient_repo.get_by_id(patient_id)
        if patient is None:
            raise EntityNotFoundError("Patient", patient_id)

        # Retrieve observations in chronological desc order
        observations = observation_repo.get_by_patient_id(patient_id=patient_id, limit=50)
        conditions = condition_repo.get_by_patient_id(patient_id=patient_id, limit=50)

        # 1. Identify latest Blood Pressure reading
        latest_bp: BloodPressureReading | None = None
        for obs in observations:
            if obs.systolic is not None or obs.diastolic is not None:
                latest_bp = BloodPressureReading(
                    systolic=obs.systolic,
                    diastolic=obs.diastolic,
                    unit=obs.unit or "mmHg",
                    effective_datetime=obs.effective_datetime,
                )
                break

        # 2. Identify latest Weight reading
        latest_weight: WeightReading | None = None
        for obs in observations:
            is_weight_code = obs.code in LOINC_WEIGHT_CODES
            has_weight_display = "weight" in (obs.display_name or "").lower()
            if (is_weight_code or has_weight_display) and obs.value_numeric is not None:
                latest_weight = WeightReading(
                    value=obs.value_numeric,
                    unit=obs.unit or "kg",
                    effective_datetime=obs.effective_datetime,
                )
                break

        return PatientSummaryResponse(
            patient=PatientDemographics.model_validate(patient),
            latest_blood_pressure=latest_bp,
            latest_weight=latest_weight,
            latest_observations=[ObservationItem.model_validate(obs) for obs in observations[:10]],
            conditions=[ConditionItem.model_validate(cond) for cond in conditions],
            generated_at=datetime.now(UTC),
        )

    @staticmethod
    def get_patient_trends(
        patient_id: int,
        trend_type: str,
        start_date: date | None,
        end_date: date | None,
        limit: int,
        db: Session,
    ) -> PatientTrendsResponse:
        """Query chronological vital signs or weight measurements for charting."""
        normalized_type = trend_type.strip().lower()
        if normalized_type not in ("bp", "weight"):
            raise ValueError(
                f"Unsupported trend type '{trend_type}'. Supported types: 'bp', 'weight'."
            )

        if start_date and end_date and start_date > end_date:
            raise ValueError("Query parameter 'start_date' cannot be after 'end_date'.")

        patient_repo = PatientRepository(session=db)
        patient = patient_repo.get_by_id(patient_id)
        if patient is None:
            raise EntityNotFoundError("Patient", patient_id)

        # Base query for patient observations with valid effective datetime
        stmt = select(Observation).where(
            Observation.patient_id == patient_id,
            Observation.effective_datetime.isnot(None),
        )

        # Apply trend-type filters
        if normalized_type == "bp":
            stmt = stmt.where(
                (Observation.systolic.isnot(None)) | (Observation.code.in_(LOINC_BP_CODES))
            )
        elif normalized_type == "weight":
            stmt = stmt.where(
                (Observation.code.in_(LOINC_WEIGHT_CODES)) | (Observation.value_numeric.isnot(None))
            )

        # Apply date boundary filters
        if start_date:
            start_dt = datetime(start_date.year, start_date.month, start_date.day, tzinfo=UTC)
            stmt = stmt.where(Observation.effective_datetime >= start_dt)
        if end_date:
            end_dt = datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59, tzinfo=UTC)
            stmt = stmt.where(Observation.effective_datetime <= end_dt)

        # Chronological ascending sort for charts
        stmt = stmt.order_by(Observation.effective_datetime.asc()).limit(limit)

        records = list(db.scalars(stmt).all())
        data_points: list[BPTrendPoint | WeightTrendPoint] = []

        if normalized_type == "bp":
            for r in records:
                if r.effective_datetime and (r.systolic is not None or r.diastolic is not None):
                    data_points.append(
                        BPTrendPoint(
                            effective_datetime=r.effective_datetime,
                            systolic=r.systolic,
                            diastolic=r.diastolic,
                            unit=r.unit or "mmHg",
                        )
                    )
        elif normalized_type == "weight":
            for r in records:
                if r.effective_datetime and r.value_numeric is not None:
                    data_points.append(
                        WeightTrendPoint(
                            effective_datetime=r.effective_datetime,
                            value=r.value_numeric,
                            unit=r.unit or "kg",
                        )
                    )

        return PatientTrendsResponse(
            patient_id=patient_id,
            trend_type=normalized_type,  # type: ignore[arg-type]
            readings_count=len(data_points),
            data=data_points,
        )
