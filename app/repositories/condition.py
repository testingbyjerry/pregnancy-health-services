from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.condition import Condition
from app.repositories.base import BaseRepository


class ConditionRepository(BaseRepository[Condition]):
    """Repository managing clinical conditions and pregnancy complications."""

    def __init__(self, session: Session) -> None:
        super().__init__(session=session, model=Condition)

    def get_by_fhir_id(self, fhir_id: str) -> Condition | None:
        """Retrieve a condition by its unique external FHIR resource identifier."""
        stmt = select(Condition).where(Condition.fhir_id == fhir_id)
        return self.session.scalars(stmt).one_or_none()

    def get_by_patient_id(
        self,
        patient_id: int,
        clinical_status: str | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> list[Condition]:
        """Fetch conditions for a patient with optional clinical status filtering."""
        stmt = select(Condition).where(Condition.patient_id == patient_id)

        if clinical_status is not None:
            stmt = stmt.where(Condition.clinical_status == clinical_status)

        stmt = stmt.order_by(Condition.onset_datetime.desc().nulls_last()).offset(skip).limit(limit)
        return list(self.session.scalars(stmt).all())

    def upsert_by_fhir_id(
        self,
        fhir_id: str,
        data: dict[str, Any],
        auto_commit: bool = True,
    ) -> tuple[Condition, bool]:
        """Insert or update condition record based on external FHIR ID."""
        condition = self.get_by_fhir_id(fhir_id)
        created = False

        if condition is None:
            condition = Condition(fhir_id=fhir_id, **data)
            self.session.add(condition)
            created = True
        else:
            for key, val in data.items():
                if hasattr(condition, key):
                    setattr(condition, key, val)
            condition.updated_at = datetime.now(UTC)

        if auto_commit:
            self.session.commit()
            self.session.refresh(condition)
        else:
            self.session.flush()

        return condition, created
