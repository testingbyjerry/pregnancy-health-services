from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.repositories.base import BaseRepository


class PatientRepository(BaseRepository[Patient]):
    """Repository handling patient persistence and FHIR identity resolution."""

    def __init__(self, session: Session) -> None:
        super().__init__(session=session, model=Patient)

    def get_by_fhir_id(self, fhir_id: str) -> Patient | None:
        """Retrieve a patient record by external FHIR patient identifier."""
        stmt = select(Patient).where(Patient.fhir_id == fhir_id)
        return self.session.scalars(stmt).one_or_none()

    def upsert_by_fhir_id(
        self,
        fhir_id: str,
        data: dict[str, Any],
        auto_commit: bool = True,
    ) -> tuple[Patient, bool]:
        """Insert or update patient based on external FHIR ID.

        Returns a tuple of (patient_instance, was_created: bool).
        """
        patient = self.get_by_fhir_id(fhir_id)
        created = False

        if patient is None:
            patient = Patient(fhir_id=fhir_id, **data)
            self.session.add(patient)
            created = True
        else:
            for key, val in data.items():
                if hasattr(patient, key):
                    setattr(patient, key, val)
            patient.updated_at = datetime.now(UTC)

        if auto_commit:
            self.session.commit()
            self.session.refresh(patient)
        else:
            self.session.flush()

        return patient, created
