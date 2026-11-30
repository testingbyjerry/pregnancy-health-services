from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class PatientDemographics(BaseModel):
    """Demographic and identification profile of a patient."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Internal system identifier")
    fhir_id: str = Field(description="External FHIR patient identifier")
    first_name: str | None = Field(default=None, description="Patient given name")
    last_name: str | None = Field(default=None, description="Patient family/surname")
    gender: str | None = Field(default=None, description="Administrative gender")
    birth_date: date | None = Field(default=None, description="Date of birth")
    contact_phone: str | None = Field(default=None, description="Primary contact telephone number")
    contact_email: str | None = Field(default=None, description="Contact email address")
