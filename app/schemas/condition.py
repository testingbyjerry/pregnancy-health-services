from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class ConditionItem(BaseModel):
    """Clinical diagnosis and health problem schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Internal system identifier")
    fhir_id: str = Field(description="External FHIR condition identifier")
    code: str = Field(description="Clinical condition code (SNOMED CT, ICD-10)")
    display_name: str | None = Field(
        default=None, description="Condition description or diagnosis title"
    )
    clinical_status: str | None = Field(default=None, description="Status (e.g. active, resolved)")
    verification_status: str | None = Field(
        default=None, description="Status (e.g. confirmed, provisional)"
    )
    onset_datetime: datetime | None = Field(default=None, description="Onset timestamp")
    recorded_date: date | None = Field(default=None, description="Recorded date")
