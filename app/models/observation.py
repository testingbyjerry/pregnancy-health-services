from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.patient import Patient


class Observation(Base):
    """Clinical observations (vitals, laboratory metrics, pregnancy monitoring) from FHIR."""

    __tablename__ = "observations"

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
        comment="External FHIR observation resource ID",
    )
    category: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
        comment="Observation category, e.g., 'vital-signs' or 'laboratory'",
    )
    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Coding system identifier (e.g., LOINC code 85354-9 for BP)",
    )
    display_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Human readable test or measurement name",
    )

    # Observation Values: generic numeric, textual, and specific BP components
    value_numeric: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Standard numeric measurement (weight, heart rate, temperature)",
    )
    value_string: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Categorical or non-numeric observation result",
    )
    systolic: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Systolic blood pressure component (mmHg)",
    )
    diastolic: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Diastolic blood pressure component (mmHg)",
    )
    unit: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Unit of measurement (e.g., kg, mmHg, bpm)",
    )

    effective_datetime: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
        comment="Clinically relevant datetime when observation was recorded",
    )
    status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="FHIR status (e.g., preliminary, final, amended)",
    )
    resource_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSON,
        nullable=True,
        comment="Raw FHIR observation resource attributes",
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
        back_populates="observations",
    )

    __table_args__ = (
        Index("ix_observations_patient_code_date", "patient_id", "code", "effective_datetime"),
    )

    def __repr__(self) -> str:
        return f"<Observation id={self.id} fhir_id={self.fhir_id!r} code={self.code!r}>"
