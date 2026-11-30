import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class VitalsInput(BaseModel):
    """Optional clinical vitals included in the chat message."""

    systolic_bp: float | None = Field(
        default=None,
        ge=40.0,
        le=300.0,
        description="Systolic blood pressure reading in mmHg (40 - 300).",
    )
    diastolic_bp: float | None = Field(
        default=None,
        ge=20.0,
        le=200.0,
        description="Diastolic blood pressure reading in mmHg (20 - 200).",
    )
    weight: float | None = Field(
        default=None,
        ge=20.0,
        le=350.0,
        description="Body weight measurement.",
    )
    weight_unit: str | None = Field(
        default="kg",
        description="Unit of weight measurement.",
    )

    @field_validator("systolic_bp", "diastolic_bp", "weight")
    @classmethod
    def validate_finite(cls, val: float | None) -> float | None:
        """Ensure numeric measurements are not NaN or infinite."""
        if val is not None and not math.isfinite(val):
            raise ValueError("Numeric vital measurement must be a finite number.")
        return val


class ChatRequest(BaseModel):
    """Inbound chat request payload from a patient or client application."""

    patient_id: int | None = Field(
        default=None,
        ge=1,
        description="Optional local patient identifier.",
    )
    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Patient query, message, or clinical description.",
    )
    vitals: VitalsInput | None = Field(
        default=None,
        description="Optional current vital signs submitted with the query.",
    )

    @field_validator("message")
    @classmethod
    def validate_non_whitespace(cls, val: str) -> str:
        """Reject messages that contain only whitespace."""
        cleaned = val.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty or contain only whitespace.")
        return cleaned


class TriggeredRuleInfo(BaseModel):
    """Public summary of a safety rule trigger."""

    model_config = ConfigDict(from_attributes=True)

    rule_id: str = Field(description="Unique deterministic rule identifier.")
    rule_name: str = Field(description="Safety protocol title.")
    severity: str = Field(description="Severity categorization: critical, high, moderate, low.")
    category: str = Field(description="Clinical domain or category.")
    reason: str = Field(description="Brief explanation of why the rule matched.")
    explanation: str = Field(description="Contextual clinical guidance note.")


class ChatResponse(BaseModel):
    """Unified response payload for both normal answers and safety triage escalations."""

    status: Literal["answered", "escalated"] = Field(
        description="Outcome of processing: 'answered' or 'escalated'."
    )
    response: str | None = Field(
        default=None,
        description="Informational AI response if not escalated; None if escalated.",
    )
    escalation_required: bool = Field(
        description="Indicates whether safety rules mandated immediate human escalation."
    )
    escalation_id: int | None = Field(
        default=None,
        description="Internal ID of the persistent triage escalation case, if created.",
    )
    triggered_rules: list[TriggeredRuleInfo] = Field(
        default_factory=list,
        description="List of all safety rules that triggered during evaluation.",
    )
    message: str = Field(description="User-facing status description.")
