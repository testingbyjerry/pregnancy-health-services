import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.integrations.fhir.client import FHIRClient, get_fhir_client
from app.integrations.fhir.exceptions import FHIRError
from app.integrations.fhir.mapper import FHIRMapper
from app.repositories.condition import ConditionRepository
from app.repositories.observation import ObservationRepository
from app.repositories.patient import PatientRepository

logger = logging.getLogger(__name__)


@dataclass
class SyncResult:
    """Summary of FHIR synchronization execution metrics."""

    patient_id: int
    patient_fhir_id: str
    patient_created: bool
    observations_synced: int
    conditions_synced: int
    errors: list[str]


class FHIRSyncService:
    """Orchestrates pulling clinical data from FHIR R4 and persisting to local database."""

    def __init__(
        self,
        fhir_client: FHIRClient | None = None,
    ) -> None:
        self.fhir_client = fhir_client or get_fhir_client()

    async def sync_patient(
        self,
        patient_fhir_id: str,
        db: Session,
    ) -> SyncResult:
        """Fetch and idempotently persist a Patient and associated clinical resources.

        Uses explicit transaction boundaries: commits on success, rolls back on critical failures.
        """
        logger.info("Initiating FHIR synchronization for patient fhir_id=%s", patient_fhir_id)

        patient_repo = PatientRepository(session=db)
        observation_repo = ObservationRepository(session=db)
        condition_repo = ConditionRepository(session=db)

        sync_errors: list[str] = []

        # 1. Fetch and Upsert Patient Resource
        raw_patient = await self.fhir_client.get_patient(patient_fhir_id)
        patient_data = FHIRMapper.map_patient(raw_patient)

        try:
            patient, created = patient_repo.upsert_by_fhir_id(
                fhir_id=patient_fhir_id,
                data=patient_data,
                auto_commit=False,
            )
            # Flush so patient.id is populated for child entity relationships
            db.flush()
        except Exception as exc:
            db.rollback()
            logger.error("Failed to persist patient fhir_id=%s: %s", patient_fhir_id, exc)
            raise

        patient_id = patient.id
        obs_synced = 0
        cond_synced = 0

        # 2. Fetch and Upsert Observations
        try:
            raw_observations = await self.fhir_client.search_observations_by_patient(
                patient_fhir_id=patient_fhir_id
            )
            for raw_obs in raw_observations:
                obs_fhir_id = raw_obs.get("id")
                if not obs_fhir_id:
                    continue
                try:
                    obs_data = FHIRMapper.map_observation(raw_obs, patient_id=patient_id)
                    observation_repo.upsert_by_fhir_id(
                        fhir_id=str(obs_fhir_id),
                        data=obs_data,
                        auto_commit=False,
                    )
                    obs_synced += 1
                except Exception as map_err:
                    msg = f"Skipping observation fhir_id={obs_fhir_id} due to mapping error: {map_err}"
                    logger.warning(msg)
                    sync_errors.append(msg)
        except FHIRError as fhir_err:
            msg = f"Failed to retrieve observations for patient {patient_fhir_id}: {fhir_err}"
            logger.warning(msg)
            sync_errors.append(msg)

        # 3. Fetch and Upsert Conditions
        try:
            raw_conditions = await self.fhir_client.search_conditions_by_patient(
                patient_fhir_id=patient_fhir_id
            )
            for raw_cond in raw_conditions:
                cond_fhir_id = raw_cond.get("id")
                if not cond_fhir_id:
                    continue
                try:
                    cond_data = FHIRMapper.map_condition(raw_cond, patient_id=patient_id)
                    condition_repo.upsert_by_fhir_id(
                        fhir_id=str(cond_fhir_id),
                        data=cond_data,
                        auto_commit=False,
                    )
                    cond_synced += 1
                except Exception as map_err:
                    msg = (
                        f"Skipping condition fhir_id={cond_fhir_id} due to mapping error: {map_err}"
                    )
                    logger.warning(msg)
                    sync_errors.append(msg)
        except FHIRError as fhir_err:
            msg = f"Failed to retrieve conditions for patient {patient_fhir_id}: {fhir_err}"
            logger.warning(msg)
            sync_errors.append(msg)

        # 4. Final Transaction Commit
        try:
            db.commit()
            logger.info(
                "Successfully synchronized patient id=%d (fhir_id=%s): %d observations, %d conditions",
                patient_id,
                patient_fhir_id,
                obs_synced,
                cond_synced,
            )
        except Exception as commit_err:
            db.rollback()
            logger.error("Commit failed for patient fhir_id=%s: %s", patient_fhir_id, commit_err)
            raise

        return SyncResult(
            patient_id=patient_id,
            patient_fhir_id=patient_fhir_id,
            patient_created=created,
            observations_synced=obs_synced,
            conditions_synced=cond_synced,
            errors=sync_errors,
        )
