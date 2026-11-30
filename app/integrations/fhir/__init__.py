"""FHIR R4 integration layer: client, constants, exceptions, and resource mapping."""

from app.integrations.fhir.client import (
    FHIRClient,
    close_fhir_client,
    get_fhir_client,
)
from app.integrations.fhir.exceptions import (
    FHIRConnectionError,
    FHIRError,
    FHIRNotFoundError,
    FHIRParseError,
    FHIRResponseError,
    FHIRTimeoutError,
)

__all__ = [
    "FHIRClient",
    "FHIRConnectionError",
    "FHIRError",
    "FHIRNotFoundError",
    "FHIRParseError",
    "FHIRResponseError",
    "FHIRTimeoutError",
    "close_fhir_client",
    "get_fhir_client",
]
