from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.escalation import Escalation
from app.repositories.base import BaseRepository


class EscalationRepository(BaseRepository[Escalation]):
    """Repository managing safety escalation events and triage workflow cases."""

    def __init__(self, session: Session) -> None:
        super().__init__(session=session, model=Escalation)

    def list_filtered(
        self,
        status: str | None = "open",
        severity: str | None = None,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[Escalation], int]:
        """Fetch paginated escalations with optional status and severity filtering along with total count."""
        stmt = select(Escalation)
        count_stmt = select(func.count(Escalation.id))

        if status is not None:
            stmt = stmt.where(Escalation.status == status)
            count_stmt = count_stmt.where(Escalation.status == status)

        if severity is not None:
            stmt = stmt.where(Escalation.severity == severity)
            count_stmt = count_stmt.where(Escalation.severity == severity)

        total = self.session.scalar(count_stmt) or 0

        stmt = stmt.order_by(Escalation.escalated_at.desc()).offset(skip).limit(limit)
        items = list(self.session.scalars(stmt).all())

        return items, total

    def list_open(self, skip: int = 0, limit: int = 50) -> list[Escalation]:
        """Fetch all unresolved escalation cases ordered by escalation timestamp descending."""
        stmt = (
            select(Escalation)
            .where(Escalation.status == "open")
            .order_by(Escalation.escalated_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(self.session.scalars(stmt).all())

    def list_by_patient_id(
        self,
        patient_id: int,
        status: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> list[Escalation]:
        """Fetch escalations associated with a specific local patient record."""
        stmt = select(Escalation).where(Escalation.patient_id == patient_id)

        if status is not None:
            stmt = stmt.where(Escalation.status == status)

        stmt = stmt.order_by(Escalation.escalated_at.desc()).offset(skip).limit(limit)
        return list(self.session.scalars(stmt).all())

    def list_by_patient_fhir_id(
        self,
        patient_fhir_id: str,
        status: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> list[Escalation]:
        """Fetch escalations associated with a FHIR patient identifier."""
        stmt = select(Escalation).where(Escalation.patient_fhir_id == patient_fhir_id)

        if status is not None:
            stmt = stmt.where(Escalation.status == status)

        stmt = stmt.order_by(Escalation.escalated_at.desc()).offset(skip).limit(limit)
        return list(self.session.scalars(stmt).all())

    def resolve(
        self,
        escalation_id: int,
        resolution_notes: str | None = None,
        auto_commit: bool = True,
    ) -> Escalation | None:
        """Mark an escalation case as resolved with optional clinical notes."""
        escalation = self.get_by_id(escalation_id)
        if escalation is None:
            return None

        escalation.status = "resolved"
        escalation.resolved_at = datetime.now(UTC)
        escalation.updated_at = datetime.now(UTC)
        if resolution_notes:
            escalation.resolution_notes = resolution_notes

        if auto_commit:
            self.session.commit()
            self.session.refresh(escalation)
        else:
            self.session.flush()

        return escalation
