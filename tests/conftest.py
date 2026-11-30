"""Reusable pytest fixtures for database isolation, dependency overrides, and repositories."""

from collections.abc import Generator
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.condition import Condition
from app.models.escalation import Escalation
from app.models.observation import Observation
from app.models.patient import Patient
from app.repositories.condition import ConditionRepository
from app.repositories.escalation import EscalationRepository
from app.repositories.observation import ObservationRepository
from app.repositories.patient import PatientRepository

# Strictly isolated in-memory test database URL
TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Provide isolated application settings specifically configured for test execution."""
    return Settings(
        environment="test",
        debug=True,
        database_url=TEST_DATABASE_URL,
        log_level="DEBUG",
    )


@pytest.fixture(scope="session")
def test_engine():
    """Create a persistent in-memory SQLite engine for the test suite duration."""
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    return engine


@pytest.fixture(scope="function")
def db_session(test_engine) -> Generator[Session, None, None]:
    """Provide a fresh, transactional database session for each test function.

    Initializes all schema tables before the test and tears them down after completion.
    """
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session: Session, test_settings: Settings) -> Generator[TestClient, None, None]:
    """FastAPI TestClient with get_db overridden to use the isolated test session."""
    app = create_app(settings=test_settings)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# Repository Fixtures
@pytest.fixture
def patient_repo(db_session: Session) -> PatientRepository:
    return PatientRepository(session=db_session)


@pytest.fixture
def observation_repo(db_session: Session) -> ObservationRepository:
    return ObservationRepository(session=db_session)


@pytest.fixture
def condition_repo(db_session: Session) -> ConditionRepository:
    return ConditionRepository(session=db_session)


@pytest.fixture
def escalation_repo(db_session: Session) -> EscalationRepository:
    return EscalationRepository(session=db_session)


# Entity Seed Fixtures
@pytest.fixture
def sample_patient(db_session: Session) -> Patient:
    """Create and persist a sample maternal patient entity."""
    patient = Patient(
        fhir_id="pat-test-001",
        first_name="Jane",
        last_name="Doe",
        gender="female",
        birth_date=date(1994, 5, 12),
        contact_phone="+1-555-0199",
        contact_email="jane.doe@example.com",
        resource_metadata={"versionId": "1"},
    )
    db_session.add(patient)
    db_session.commit()
    db_session.refresh(patient)
    return patient


@pytest.fixture
def sample_observation(db_session: Session, sample_patient: Patient) -> Observation:
    """Create and persist a sample blood pressure observation entity."""
    obs = Observation(
        patient_id=sample_patient.id,
        fhir_id="obs-test-001",
        category="vital-signs",
        code="85354-9",
        display_name="Blood Pressure panel",
        systolic=120.0,
        diastolic=80.0,
        unit="mmHg",
        effective_datetime=datetime.now(UTC),
        status="final",
    )
    db_session.add(obs)
    db_session.commit()
    db_session.refresh(obs)
    return obs


@pytest.fixture
def sample_condition(db_session: Session, sample_patient: Patient) -> Condition:
    """Create and persist a sample gestational condition entity."""
    cond = Condition(
        patient_id=sample_patient.id,
        fhir_id="cond-test-001",
        code="11687002",
        display_name="Gestational diabetes mellitus",
        clinical_status="active",
        verification_status="confirmed",
        recorded_date=date(2026, 3, 1),
    )
    db_session.add(cond)
    db_session.commit()
    db_session.refresh(cond)
    return cond


@pytest.fixture
def sample_escalation(db_session: Session, sample_patient: Patient) -> Escalation:
    """Create and persist a sample triage escalation entity."""
    esc = Escalation(
        patient_id=sample_patient.id,
        patient_fhir_id=sample_patient.fhir_id,
        message_reference="msg-ref-001",
        message_content="Patient reports severe headache and blurry vision at 34 weeks.",
        rule_id="RULE_PREECLAMPSIA_WARNING",
        rule_name="Preeclampsia Symptom Cluster Alert",
        severity="critical",
        status="open",
    )
    db_session.add(esc)
    db_session.commit()
    db_session.refresh(esc)
    return esc
