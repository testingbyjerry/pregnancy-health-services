from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.patient import Patient


class Condition(Base):
    """Clinical diagnoses, problems, and pregnancy health conditions from FHIR."""

    __tablename__ = "conditions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    fhir_id: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
        comment="External FHIR condition resource ID",
    )
    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Diagnosis code (SNOMED CT, ICD-10, etc.)",
    )
    display_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Human readable diagnosis name (e.g. Gestational Hypertension)",
    )
    clinical_status: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
        comment="Status such as 'active', 'recurrence', 'relapse', 'resolved'",
    )
    verification_status: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Status such as 'confirmed', 'provisional', 'differential'",
    )
    onset_datetime: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Estimated or actual datetime when condition began",
    )
    recorded_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        comment="Date the condition was officially entered into the clinical record",
    )
    resource_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSON,
        nullable=True,
        comment="Raw FHIR condition resource details",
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
    patient: Mapped["Patient"] = relationship(
        "Patient",
        back_populates="conditions",
    )

    __table_args__ = (Index("ix_conditions_patient_status", "patient_id", "clinical_status"),)

    def __repr__(self) -> str:
        return f"<Condition id={self.id} fhir_id={self.fhir_id!r} code={self.code!r}>"
