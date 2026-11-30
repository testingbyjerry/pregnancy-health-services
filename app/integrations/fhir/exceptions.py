"""FHIR integration error classes preventing internal leakage to API consumers."""


class FHIRError(Exception):
    """Base exception for all FHIR communication and parsing failures."""

    def __init__(self, message: str = "A FHIR integration error occurred.") -> None:
        super().__init__(message)
        self.message = message


class FHIRConnectionError(FHIRError):
    """Raised when connection to the FHIR server fails or is refused."""

    def __init__(self, message: str = "Unable to connect to the FHIR server.") -> None:
        super().__init__(message)


class FHIRTimeoutError(FHIRError):
    """Raised when an HTTP request to the FHIR server times out."""

    def __init__(self, message: str = "FHIR server request timed out.") -> None:
        super().__init__(message)


class FHIRNotFoundError(FHIRError):
    """Raised when the requested FHIR resource does not exist (HTTP 404)."""

    def __init__(self, resource_type: str, resource_id: str) -> None:
        super().__init__(f"FHIR {resource_type} with ID '{resource_id}' was not found.")
        self.resource_type = resource_type
        self.resource_id = resource_id


class FHIRResponseError(FHIRError):
    """Raised when the FHIR server returns an unexpected error status code (e.g. 5xx)."""

    def __init__(self, status_code: int, message: str = "FHIR server returned an error.") -> None:
        super().__init__(f"{message} (HTTP {status_code})")
        self.status_code = status_code


class FHIRParseError(FHIRError):
    """Raised when FHIR response content cannot be parsed as valid JSON or expected Bundle."""

    def __init__(self, message: str = "Failed to parse FHIR response structure.") -> None:
        super().__init__(message)
