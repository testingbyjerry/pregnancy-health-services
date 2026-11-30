from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Date, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.condition import Condition
    from app.models.escalation import Escalation
    from app.models.observation import Observation


class Patient(Base):
    """Normalized patient entity synchronized from external FHIR systems."""

    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fhir_id: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
        comment="External FHIR patient resource ID",
    )
    first_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    gender: Mapped[str | None] = mapped_column(String(32), nullable=True)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resource_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSON,
        nullable=True,
        comment="Raw FHIR resource metadata (versionId, lastUpdated, tags)",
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
    observations: Mapped[list["Observation"]] = relationship(
        "Observation",
        back_populates="patient",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    conditions: Mapped[list["Condition"]] = relationship(
        "Condition",
        back_populates="patient",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    escalations: Mapped[list["Escalation"]] = relationship(
        "Escalation",
        back_populates="patient",
    )

    def __repr__(self) -> str:
        return f"<Patient id={self.id} fhir_id={self.fhir_id!r} name='{self.first_name} {self.last_name}'>"
