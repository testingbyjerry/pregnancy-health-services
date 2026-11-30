from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EscalationItem(BaseModel):
    """Schema representing a persistent clinical escalation case."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Unique escalation case identifier.")
    patient_id: int | None = Field(default=None, description="Local patient ID if linked.")
    patient_fhir_id: str | None = Field(
        default=None, description="External FHIR patient ID if linked."
    )
    message_reference: str | None = Field(
        default=None, description="Client message tracking reference."
    )
    message_content: str | None = Field(
        default=None, description="Message excerpt that caused escalation."
    )
    rule_id: str = Field(description="Primary triggered safety rule identifier.")
    rule_name: str = Field(description="Primary triggered safety rule title.")
    severity: str = Field(description="Severity: critical, high, moderate, low.")
    status: str = Field(description="Status: open, in_review, resolved, dismissed.")
    triggered_rules: list[dict[str, Any]] | None = Field(
        default=None,
        description="Detailed list of all rules triggered during evaluation.",
    )
    escalated_at: datetime = Field(description="UTC timestamp when case was opened.")
    resolved_at: datetime | None = Field(default=None, description="UTC timestamp of resolution.")
    resolution_notes: str | None = Field(
        default=None, description="Clinical triage notes upon resolution."
    )


class EscalationsListResponse(BaseModel):
    """Paginated collection of triage escalation cases."""

    items: list[EscalationItem] = Field(
        description="List of escalation records for the current page."
    )
    total: int = Field(description="Total number of escalation cases matching query criteria.")
    page: int = Field(description="Current 1-based page index.")
    page_size: int = Field(description="Number of records returned per page.")
    total_pages: int = Field(description="Total number of pages available.")
