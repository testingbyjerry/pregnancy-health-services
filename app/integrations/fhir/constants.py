"""Clinical coding constants and standard FHIR resource identifiers."""

# FHIR MIME Types
FHIR_JSON_MIME_TYPE = "application/fhir+json"
JSON_MIME_TYPE = "application/json"

# LOINC Codes for Maternal Health Monitoring
LOINC_BP_PANEL = "85354-9"
LOINC_BP_SYSTOLIC = "8480-6"
LOINC_BP_DIASTOLIC = "8462-4"
LOINC_BODY_WEIGHT = "29463-7"
LOINC_BODY_WEIGHT_ALT = "3141-9"
LOINC_HEART_RATE = "8867-4"

# Set of all recognized Blood Pressure LOINC codes
LOINC_BP_CODES = {LOINC_BP_PANEL, LOINC_BP_SYSTOLIC, LOINC_BP_DIASTOLIC}
LOINC_WEIGHT_CODES = {LOINC_BODY_WEIGHT, LOINC_BODY_WEIGHT_ALT}

# Observation Categories
CATEGORY_VITAL_SIGNS = "vital-signs"
CATEGORY_LABORATORY = "laboratory"

# Resource Types
RESOURCE_PATIENT = "Patient"
RESOURCE_OBSERVATION = "Observation"
RESOURCE_CONDITION = "Condition"
RESOURCE_BUNDLE = "Bundle"

# Search and Pagination Limits
DEFAULT_SEARCH_PAGE_SIZE = 50
MAX_SEARCH_PAGES = 10
