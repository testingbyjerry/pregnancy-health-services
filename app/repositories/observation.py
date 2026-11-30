from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.observation import Observation
from app.repositories.base import BaseRepository


class ObservationRepository(BaseRepository[Observation]):
    """Repository handling clinical observation retrieval and upserting."""

    def __init__(self, session: Session) -> None:
        super().__init__(session=session, model=Observation)

    def get_by_fhir_id(self, fhir_id: str) -> Observation | None:
        """Retrieve an observation by its unique external FHIR resource identifier."""
        stmt = select(Observation).where(Observation.fhir_id == fhir_id)
        return self.session.scalars(stmt).one_or_none()

    def get_by_patient_id(
        self,
        patient_id: int,
        category: str | None = None,
        code: str | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> list[Observation]:
        """Fetch chronological observations for a patient with optional category/code filters."""
        stmt = select(Observation).where(Observation.patient_id == patient_id)

        if category is not None:
            stmt = stmt.where(Observation.category == category)
        if code is not None:
            stmt = stmt.where(Observation.code == code)

        stmt = (
            stmt.order_by(Observation.effective_datetime.desc().nulls_last())
            .offset(skip)
            .limit(limit)
        )
        return list(self.session.scalars(stmt).all())

    def upsert_by_fhir_id(
        self,
        fhir_id: str,
        data: dict[str, Any],
        auto_commit: bool = True,
    ) -> tuple[Observation, bool]:
        """Insert or update observation record based on external FHIR ID."""
        observation = self.get_by_fhir_id(fhir_id)
        created = False

        if observation is None:
            observation = Observation(fhir_id=fhir_id, **data)
            self.session.add(observation)
            created = True
        else:
            for key, val in data.items():
                if hasattr(observation, key):
                    setattr(observation, key, val)
            observation.updated_at = datetime.now(UTC)

        if auto_commit:
            self.session.commit()
            self.session.refresh(observation)
        else:
            self.session.flush()

        return observation, created
