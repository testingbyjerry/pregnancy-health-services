from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.patient import Patient


class Escalation(Base):
    """Clinical triage escalation case triggered by safety evaluation rules."""

    __tablename__ = "escalations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Local foreign key reference when patient is registered in database",
    )
    patient_fhir_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
        comment="External FHIR patient reference if local patient record does not yet exist",
    )
    message_reference: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Correlation ID or client message tracking identifier",
    )
    message_content: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Patient query or transcript snippet that triggered triage escalation",
    )
    rule_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Deterministic rule identifier (e.g., 'RED_FLAG_BP_CRISIS')",
    )
    rule_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Human-readable safety protocol name",
    )
    severity: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        comment="Severity categorization: 'critical', 'high', 'moderate', 'low'",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="open",
        index=True,
        comment="Triage status: 'open', 'in_review', 'resolved', 'dismissed'",
    )
    triggered_rules: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON,
        nullable=True,
        comment="Detailed breakdown of all safety rules triggered during evaluation",
    )
    escalated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
        index=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when clinician or system closed the escalation",
    )
    resolution_notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Clinical or triage notes detailing how escalation was handled",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    patient: Mapped["Patient | None"] = relationship(
        "Patient",
        back_populates="escalations",
    )

    __table_args__ = (
        Index("ix_escalations_status_escalated_at", "status", "escalated_at"),
        Index("ix_escalations_patient_status", "patient_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Escalation id={self.id} rule={self.rule_id!r} severity={self.severity!r} status={self.status!r}>"
