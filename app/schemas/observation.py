from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ObservationItem(BaseModel):
    """Clinical measurement record schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Internal system identifier")
    fhir_id: str = Field(description="External FHIR observation identifier")
    category: str | None = Field(default=None, description="Clinical category (e.g., vital-signs)")
    code: str = Field(description="Standard coding code (e.g. LOINC code)")
    display_name: str | None = Field(default=None, description="Human readable measurement label")
    value_numeric: float | None = Field(default=None, description="Numeric measurement value")
    value_string: str | None = Field(
        default=None, description="Textual or non-numeric observation result"
    )
    systolic: float | None = Field(default=None, description="Systolic blood pressure (mmHg)")
    diastolic: float | None = Field(default=None, description="Diastolic blood pressure (mmHg)")
    unit: str | None = Field(default=None, description="Unit of measure (e.g. mmHg, kg)")
    effective_datetime: datetime | None = Field(
        default=None, description="Observation measurement datetime in UTC"
    )
    status: str | None = Field(default=None, description="Observation status (e.g. final)")
