import logging
from datetime import UTC, date, datetime
from typing import Any

from app.integrations.fhir.constants import (
    LOINC_BP_DIASTOLIC,
    LOINC_BP_SYSTOLIC,
)

logger = logging.getLogger(__name__)


def parse_fhir_date(date_str: str | None) -> date | None:
    """Parse FHIR date string ('YYYY-MM-DD', 'YYYY-MM', or 'YYYY') safely."""
    if not date_str:
        return None

    cleaned = date_str.strip()
    try:
        if len(cleaned) == 4:
            return date(int(cleaned), 1, 1)
        elif len(cleaned) == 7:
            parts = cleaned.split("-")
            return date(int(parts[0]), int(parts[1]), 1)
        else:
            return date.fromisoformat(cleaned[:10])
    except (ValueError, TypeError) as exc:
        logger.debug("Unable to parse FHIR date string %r: %s", date_str, exc)
        return None


def parse_fhir_datetime(dt_str: str | None) -> datetime | None:
    """Parse ISO8601 FHIR datetime string into an offset-aware UTC datetime."""
    if not dt_str:
        return None

    cleaned = dt_str.strip()
    try:
        # Replace trailing 'Z' with UTC offset '+00:00' for fromisoformat compatibility
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"

        # If date only, treat as midnight UTC
        if len(cleaned) <= 10:
            parsed_d = date.fromisoformat(cleaned)
            return datetime(parsed_d.year, parsed_d.month, parsed_d.day, tzinfo=UTC)

        parsed_dt = datetime.fromisoformat(cleaned)
        if parsed_dt.tzinfo is None:
            parsed_dt = parsed_dt.replace(tzinfo=UTC)
        return parsed_dt.astimezone(UTC)
    except (ValueError, TypeError) as exc:
        logger.debug("Unable to parse FHIR datetime string %r: %s", dt_str, exc)
        return None


class FHIRMapper:
    """Transforms raw FHIR R4 JSON payloads into database model attributes."""

    @staticmethod
    def map_patient(raw: dict[str, Any]) -> dict[str, Any]:
        """Transform a FHIR Patient resource into a Patient model attribute dictionary."""
        # Extract name information (first official or usual, else first available)
        first_name: str | None = None
        last_name: str | None = None

        names = raw.get("name", [])
        if names and isinstance(names, list):
            preferred_name = next(
                (n for n in names if n.get("use") in ("official", "usual")),
                names[0],
            )
            given_names = preferred_name.get("given", [])
            if given_names and isinstance(given_names, list):
                first_name = " ".join(str(g) for g in given_names if g)
            last_name = preferred_name.get("family")

        # Extract contact information
        contact_phone: str | None = None
        contact_email: str | None = None
        for telecom in raw.get("telecom", []):
            system = telecom.get("system")
            value = telecom.get("value")
            if system == "phone" and value and not contact_phone:
                contact_phone = str(value)
            elif system == "email" and value and not contact_email:
                contact_email = str(value)

        return {
            "first_name": first_name,
            "last_name": last_name,
            "gender": raw.get("gender"),
            "birth_date": parse_fhir_date(raw.get("birthDate")),
            "contact_phone": contact_phone,
            "contact_email": contact_email,
            "resource_metadata": raw.get("meta"),
        }

    @staticmethod
    def map_observation(raw: dict[str, Any], patient_id: int) -> dict[str, Any]:
        """Transform a FHIR Observation resource into an Observation model attribute dictionary."""
        # Category
        category_code: str | None = None
        categories = raw.get("category", [])
        if categories and isinstance(categories, list):
            codings = categories[0].get("coding", [])
            if codings:
                category_code = codings[0].get("code")

        # Primary observation code & display
        code_obj = raw.get("code", {})
        codings = code_obj.get("coding", [])
        primary_code = codings[0].get("code", "unknown") if codings else "unknown"
        display_name = codings[0].get("display") if codings else code_obj.get("text")

        # Value parsing
        value_numeric: float | None = None
        value_string: str | None = None
        systolic: float | None = None
        diastolic: float | None = None
        unit: str | None = None

        # Check for Blood Pressure or multi-component observations
        components = raw.get("component", [])
        if components and isinstance(components, list):
            for comp in components:
                comp_code_obj = comp.get("code", {})
                comp_codings = comp_code_obj.get("coding", [])
                comp_code = comp_codings[0].get("code") if comp_codings else None

                val_qty = comp.get("valueQuantity", {})
                val = val_qty.get("value")
                comp_unit = val_qty.get("unit")

                if comp_code in (LOINC_BP_SYSTOLIC, "8480-6"):
                    systolic = float(val) if val is not None else None
                    if comp_unit:
                        unit = comp_unit
                elif comp_code in (LOINC_BP_DIASTOLIC, "8462-4"):
                    diastolic = float(val) if val is not None else None
                    if comp_unit:
                        unit = comp_unit

        # Standard simple quantity value
        if value_numeric is None and "valueQuantity" in raw:
            qty = raw["valueQuantity"]
            val = qty.get("value")
            if val is not None:
                try:
                    value_numeric = float(val)
                except (ValueError, TypeError):
                    value_string = str(val)
            if not unit:
                unit = qty.get("unit")

        # String or CodeableConcept value
        if "valueString" in raw:
            value_string = str(raw["valueString"])
        elif "valueCodeableConcept" in raw:
            vcc = raw["valueCodeableConcept"]
            vcc_codings = vcc.get("coding", [])
            value_string = vcc_codings[0].get("display") if vcc_codings else vcc.get("text")

        # Datetime
        effective_dt = parse_fhir_datetime(
            raw.get("effectiveDateTime") or raw.get("effectiveInstant") or raw.get("issued")
        )

        return {
            "patient_id": patient_id,
            "category": category_code,
            "code": primary_code,
            "display_name": display_name,
            "value_numeric": value_numeric,
            "value_string": value_string,
            "systolic": systolic,
            "diastolic": diastolic,
            "unit": unit,
            "effective_datetime": effective_dt,
            "status": raw.get("status"),
            "resource_metadata": raw.get("meta"),
        }

    @staticmethod
    def map_condition(raw: dict[str, Any], patient_id: int) -> dict[str, Any]:
        """Transform a FHIR Condition resource into a Condition model attribute dictionary."""
        # Code & display
        code_obj = raw.get("code", {})
        codings = code_obj.get("coding", [])
        primary_code = codings[0].get("code", "unknown") if codings else "unknown"
        display_name = codings[0].get("display") if codings else code_obj.get("text")

        # Clinical status
        clinical_status: str | None = None
        cs_obj = raw.get("clinicalStatus", {})
        cs_codings = cs_obj.get("coding", [])
        if cs_codings:
            clinical_status = cs_codings[0].get("code")
        elif cs_obj.get("text"):
            clinical_status = cs_obj.get("text")

        # Verification status
        verification_status: str | None = None
        vs_obj = raw.get("verificationStatus", {})
        vs_codings = vs_obj.get("coding", [])
        if vs_codings:
            verification_status = vs_codings[0].get("code")
        elif vs_obj.get("text"):
            verification_status = vs_obj.get("text")

        # Timestamps
        onset_dt = parse_fhir_datetime(raw.get("onsetDateTime"))
        recorded_d = parse_fhir_date(raw.get("recordedDate"))

        return {
            "patient_id": patient_id,
            "code": primary_code,
            "display_name": display_name,
            "clinical_status": clinical_status,
            "verification_status": verification_status,
            "onset_datetime": onset_dt,
            "recorded_date": recorded_d,
            "resource_metadata": raw.get("meta"),
        }
