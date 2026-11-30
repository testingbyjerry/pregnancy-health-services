"""Integration tests for database persistence, repositories, and FHIR synchronization."""

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.orm import Session

from app.models.escalation import Escalation
from app.models.observation import Observation
from app.models.patient import Patient
from app.repositories.escalation import EscalationRepository
from app.repositories.observation import ObservationRepository
from app.repositories.patient import PatientRepository
from app.services.fhir_sync_service import FHIRSyncService


def test_patient_repository_create_and_upsert(db_session: Session):
    repo = PatientRepository(session=db_session)

    # 1. First upsert (creation)
    patient, created = repo.upsert_by_fhir_id(
        fhir_id="pat-integration-01",
        data={
            "first_name": "Sarah",
            "last_name": "Connor",
            "gender": "female",
            "birth_date": date(1985, 11, 29),
        },
    )
    assert created is True
    assert patient.id is not None
    assert patient.first_name == "Sarah"

    # 2. Second upsert (update - same fhir_id)
    updated_patient, created_second = repo.upsert_by_fhir_id(
        fhir_id="pat-integration-01",
        data={
            "contact_phone": "555-9999",
            "contact_email": "sarah@example.com",
        },
    )
    assert created_second is False
    assert updated_patient.id == patient.id
    assert updated_patient.contact_phone == "555-9999"

    # Total patient count should still be 1
    assert len(repo.list_all()) == 1


def test_observation_repository_history(db_session: Session, sample_patient: Patient):
    repo = ObservationRepository(session=db_session)

    # Add 2 observations with different dates
    obs1 = Observation(
        patient_id=sample_patient.id,
        fhir_id="obs-hist-01",
        category="vital-signs",
        code="85354-9",
        systolic=118.0,
        diastolic=76.0,
        effective_datetime=datetime(2026, 4, 1, 10, 0, tzinfo=UTC),
    )
    obs2 = Observation(
        patient_id=sample_patient.id,
        fhir_id="obs-hist-02",
        category="vital-signs",
        code="85354-9",
        systolic=125.0,
        diastolic=82.0,
        effective_datetime=datetime(2026, 5, 1, 10, 0, tzinfo=UTC),
    )
    repo.create(obs1)
    repo.create(obs2)

    # Query chronological history (descending)
    history = repo.get_by_patient_id(sample_patient.id, code="85354-9")
    assert len(history) >= 2
    assert history[0].effective_datetime > history[1].effective_datetime


def test_escalation_repository_filtering(db_session: Session, sample_patient: Patient):
    repo = EscalationRepository(session=db_session)

    esc_open = Escalation(
        patient_id=sample_patient.id,
        rule_id="RULE_TEST_1",
        rule_name="Open Case",
        severity="critical",
        status="open",
    )
    esc_resolved = Escalation(
        patient_id=sample_patient.id,
        rule_id="RULE_TEST_2",
        rule_name="Resolved Case",
        severity="high",
        status="resolved",
    )
    repo.create(esc_open)
    repo.create(esc_resolved)

    # Filter status="open"
    open_cases, total_open = repo.list_filtered(status="open")
    assert total_open >= 1
    assert all(c.status == "open" for c in open_cases)

    # Filter severity="critical"
    crit_cases, total_crit = repo.list_filtered(severity="critical")
    assert total_crit >= 1


@pytest.mark.asyncio
async def test_fhir_sync_service_orchestration(db_session: Session):
    """Test FHIRSyncService with mocked external HTTP FHIR client."""
    mock_fhir = AsyncMock()

    # Mock Patient
    mock_fhir.get_patient.return_value = {
        "resourceType": "Patient",
        "id": "pat-mock-99",
        "name": [{"use": "official", "family": "Jenkins", "given": ["Maria"]}],
        "gender": "female",
        "birthDate": "1993-02-14",
    }

    # Mock Observations (1 BP, 1 Weight)
    mock_fhir.search_observations_by_patient.return_value = [
        {
            "resourceType": "Observation",
            "id": "obs-bp-mock",
            "category": [{"coding": [{"code": "vital-signs"}]}],
            "code": {"coding": [{"code": "85354-9", "display": "Blood Pressure"}]},
            "effectiveDateTime": "2026-05-20T10:00:00Z",
            "component": [
                {
                    "code": {"coding": [{"code": "8480-6"}]},
                    "valueQuantity": {"value": 120, "unit": "mmHg"},
                },
                {
                    "code": {"coding": [{"code": "8462-4"}]},
                    "valueQuantity": {"value": 80, "unit": "mmHg"},
                },
            ],
        },
        {
            "resourceType": "Observation",
            "id": "obs-wt-mock",
            "category": [{"coding": [{"code": "vital-signs"}]}],
            "code": {"coding": [{"code": "29463-7", "display": "Body Weight"}]},
            "effectiveDateTime": "2026-05-20T10:00:00Z",
            "valueQuantity": {"value": 65.0, "unit": "kg"},
        },
    ]

    # Mock Conditions
    mock_fhir.search_conditions_by_patient.return_value = [
        {
            "resourceType": "Condition",
            "id": "cond-mock-01",
            "code": {"coding": [{"code": "11687002", "display": "Gestational diabetes"}]},
            "clinicalStatus": {"coding": [{"code": "active"}]},
            "recordedDate": "2026-05-01",
        }
    ]

    sync_service = FHIRSyncService(fhir_client=mock_fhir)
    result = await sync_service.sync_patient(patient_fhir_id="pat-mock-99", db=db_session)

    assert result.patient_fhir_id == "pat-mock-99"
    assert result.patient_created is True
    assert result.observations_synced == 2
    assert result.conditions_synced == 1
    assert len(result.errors) == 0

    # Verify entities exist in database
    patient_repo = PatientRepository(session=db_session)
    persisted_patient = patient_repo.get_by_fhir_id("pat-mock-99")
    assert persisted_patient is not None
    assert persisted_patient.first_name == "Maria"

    obs_repo = ObservationRepository(session=db_session)
    persisted_obs = obs_repo.get_by_patient_id(persisted_patient.id)
    assert len(persisted_obs) == 2
