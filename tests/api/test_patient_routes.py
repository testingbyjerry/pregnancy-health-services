"""API integration test suite for Patient Summary and Trends endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.condition import Condition
from app.models.observation import Observation
from app.models.patient import Patient


def test_get_patient_summary_not_found(client: TestClient):
    response = client.get("/api/v1/patients/9999/summary")
    assert response.status_code == 404
    data = response.json()
    assert "not found" in data["detail"].lower()


def test_get_patient_summary_success(
    client: TestClient,
    sample_patient: Patient,
    sample_observation: Observation,
    sample_condition: Condition,
):
    response = client.get(f"/api/v1/patients/{sample_patient.id}/summary")
    assert response.status_code == 200
    data = response.json()

    assert data["patient"]["id"] == sample_patient.id
    assert data["patient"]["fhir_id"] == sample_patient.fhir_id
    assert data["patient"]["first_name"] == "Jane"

    # Latest BP
    assert data["latest_blood_pressure"] is not None
    assert data["latest_blood_pressure"]["systolic"] == 120.0
    assert data["latest_blood_pressure"]["diastolic"] == 80.0

    # Conditions list
    assert len(data["conditions"]) == 1
    assert data["conditions"][0]["code"] == "11687002"


def test_get_patient_summary_empty_history(client: TestClient, db_session: Session):
    patient = Patient(fhir_id="pat-empty", first_name="Empty", last_name="Patient")
    db_session.add(patient)
    db_session.commit()
    db_session.refresh(patient)

    response = client.get(f"/api/v1/patients/{patient.id}/summary")
    assert response.status_code == 200
    data = response.json()
    assert data["latest_blood_pressure"] is None
    assert data["latest_weight"] is None
    assert data["latest_observations"] == []
    assert data["conditions"] == []


def test_get_patient_trends_bp(
    client: TestClient,
    sample_patient: Patient,
    sample_observation: Observation,
):
    response = client.get(f"/api/v1/patients/{sample_patient.id}/trends?type=bp")
    assert response.status_code == 200
    data = response.json()
    assert data["trend_type"] == "bp"
    assert data["readings_count"] >= 1
    assert data["data"][0]["systolic"] == 120.0
    assert data["data"][0]["diastolic"] == 80.0


def test_get_patient_trends_invalid_type(client: TestClient, sample_patient: Patient):
    response = client.get(f"/api/v1/patients/{sample_patient.id}/trends?type=heart_rate")
    assert response.status_code == 422 or response.status_code == 400


def test_get_patient_trends_invalid_date_range(client: TestClient, sample_patient: Patient):
    response = client.get(
        f"/api/v1/patients/{sample_patient.id}/trends?type=bp&start_date=2026-06-10&end_date=2026-05-01"
    )
    assert response.status_code == 400
    assert "start_date" in response.json()["detail"]


def test_get_patient_trends_not_found(client: TestClient):
    response = client.get("/api/v1/patients/9999/trends?type=bp")
    assert response.status_code == 404
