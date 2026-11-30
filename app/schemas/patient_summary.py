from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.condition import ConditionItem
from app.schemas.observation import ObservationItem
from app.schemas.patient import PatientDemographics


class BloodPressureReading(BaseModel):
    """Latest blood pressure measurement."""

    systolic: float | None = Field(default=None, description="Systolic reading (mmHg)")
    diastolic: float | None = Field(default=None, description="Diastolic reading (mmHg)")
    unit: str | None = Field(default="mmHg", description="Blood pressure unit")
    effective_datetime: datetime | None = Field(
        default=None, description="Timestamp of measurement"
    )


class WeightReading(BaseModel):
    """Latest body weight measurement."""

    value: float | None = Field(default=None, description="Weight measurement value")
    unit: str | None = Field(default="kg", description="Weight measurement unit")
    effective_datetime: datetime | None = Field(
        default=None, description="Timestamp of measurement"
    )


class PatientSummaryResponse(BaseModel):
    """Aggregated clinical summary for a maternal patient."""

    patient: PatientDemographics = Field(description="Patient demographic profile")
    latest_blood_pressure: BloodPressureReading | None = Field(
        default=None,
        description="Most recent blood pressure assessment",
    )
    latest_weight: WeightReading | None = Field(
        default=None,
        description="Most recent weight assessment",
    )
    latest_observations: list[ObservationItem] = Field(
        default_factory=list,
        description="Recent clinical observations",
    )
    conditions: list[ConditionItem] = Field(
        default_factory=list,
        description="Documented maternal and health conditions",
    )
    generated_at: datetime = Field(
        description="UTC timestamp when summary was composed",
    )
