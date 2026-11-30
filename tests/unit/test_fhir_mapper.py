"""Unit tests for FHIR R4 resource mapper and value normalizers."""

from datetime import UTC, date, datetime

from app.integrations.fhir.constants import (
    LOINC_BP_DIASTOLIC,
    LOINC_BP_PANEL,
    LOINC_BP_SYSTOLIC,
)
from app.integrations.fhir.mapper import (
    FHIRMapper,
    parse_fhir_date,
    parse_fhir_datetime,
)


def test_parse_fhir_date():
    assert parse_fhir_date("1995-04-20") == date(1995, 4, 20)
    assert parse_fhir_date("1995-04") == date(1995, 4, 1)
    assert parse_fhir_date("1995") == date(1995, 1, 1)
    assert parse_fhir_date(None) is None
    assert parse_fhir_date("invalid-date") is None


def test_parse_fhir_datetime():
    dt_z = parse_fhir_datetime("2026-05-10T14:30:00Z")
    assert dt_z == datetime(2026, 5, 10, 14, 30, tzinfo=UTC)

    dt_offset = parse_fhir_datetime("2026-05-10T10:30:00-04:00")
    assert dt_offset == datetime(2026, 5, 10, 14, 30, tzinfo=UTC)

    dt_date_only = parse_fhir_datetime("2026-05-10")
    assert dt_date_only == datetime(2026, 5, 10, 0, 0, tzinfo=UTC)

    assert parse_fhir_datetime(None) is None
    assert parse_fhir_datetime("invalid") is None


def test_map_patient_complete():
    raw = {
        "id": "pat-123",
        "name": [
            {
                "use": "official",
                "family": "Smith",
                "given": ["Alice", "Marie"],
            }
        ],
        "gender": "female",
        "birthDate": "1992-08-15",
        "telecom": [
            {"system": "phone", "value": "555-1234"},
            {"system": "email", "value": "alice@example.com"},
        ],
        "meta": {"versionId": "2"},
    }

    mapped = FHIRMapper.map_patient(raw)
    assert mapped["first_name"] == "Alice Marie"
    assert mapped["last_name"] == "Smith"
    assert mapped["gender"] == "female"
    assert mapped["birth_date"] == date(1992, 8, 15)
    assert mapped["contact_phone"] == "555-1234"
    assert mapped["contact_email"] == "alice@example.com"
    assert mapped["resource_metadata"] == {"versionId": "2"}


def test_map_patient_missing_fields():
    raw = {"id": "pat-incomplete"}
    mapped = FHIRMapper.map_patient(raw)
    assert mapped["first_name"] is None
    assert mapped["last_name"] is None
    assert mapped["gender"] is None
    assert mapped["birth_date"] is None
    assert mapped["contact_phone"] is None
    assert mapped["contact_email"] is None


def test_map_observation_blood_pressure_components():
    raw = {
        "id": "obs-bp-01",
        "category": [{"coding": [{"code": "vital-signs"}]}],
        "code": {
            "coding": [{"code": LOINC_BP_PANEL, "display": "Blood Pressure"}],
        },
        "effectiveDateTime": "2026-06-01T10:00:00Z",
        "status": "final",
        "component": [
            {
                "code": {"coding": [{"code": LOINC_BP_SYSTOLIC}]},
                "valueQuantity": {"value": 138, "unit": "mmHg"},
            },
            {
                "code": {"coding": [{"code": LOINC_BP_DIASTOLIC}]},
                "valueQuantity": {"value": 88, "unit": "mmHg"},
            },
        ],
    }

    mapped = FHIRMapper.map_observation(raw, patient_id=1)
    assert mapped["patient_id"] == 1
    assert mapped["category"] == "vital-signs"
    assert mapped["code"] == LOINC_BP_PANEL
    assert mapped["display_name"] == "Blood Pressure"
    assert mapped["systolic"] == 138.0
    assert mapped["diastolic"] == 88.0
    assert mapped["unit"] == "mmHg"
    assert mapped["status"] == "final"
    assert mapped["effective_datetime"] == datetime(2026, 6, 1, 10, 0, tzinfo=UTC)


def test_map_observation_numeric_weight():
    raw = {
        "id": "obs-wt-01",
        "category": [{"coding": [{"code": "vital-signs"}]}],
        "code": {
            "coding": [{"code": "29463-7", "display": "Body Weight"}],
        },
        "valueQuantity": {"value": 68.5, "unit": "kg"},
        "effectiveDateTime": "2026-06-02T08:30:00Z",
        "status": "final",
    }

    mapped = FHIRMapper.map_observation(raw, patient_id=1)
    assert mapped["value_numeric"] == 68.5
    assert mapped["unit"] == "kg"
    assert mapped["systolic"] is None
    assert mapped["diastolic"] is None


def test_map_condition():
    raw = {
        "id": "cond-01",
        "code": {
            "coding": [{"code": "O13.9", "display": "Gestational hypertension"}],
        },
        "clinicalStatus": {"coding": [{"code": "active"}]},
        "verificationStatus": {"coding": [{"code": "confirmed"}]},
        "onsetDateTime": "2026-05-15T00:00:00Z",
        "recordedDate": "2026-05-16",
    }

    mapped = FHIRMapper.map_condition(raw, patient_id=1)
    assert mapped["patient_id"] == 1
    assert mapped["code"] == "O13.9"
    assert mapped["display_name"] == "Gestational hypertension"
    assert mapped["clinical_status"] == "active"
    assert mapped["verification_status"] == "confirmed"
    assert mapped["onset_datetime"] == datetime(2026, 5, 15, 0, 0, tzinfo=UTC)
    assert mapped["recorded_date"] == date(2026, 5, 16)
