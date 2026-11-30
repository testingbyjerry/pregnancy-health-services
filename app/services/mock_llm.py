import logging
from typing import Any, Protocol

logger = logging.getLogger(__name__)

STANDARD_DISCLAIMER_RESPONSE = (
    "Thank you for reaching out. I can provide general, evidence-informed pregnancy "
    "wellness and educational support. However, please remember that I am an automated "
    "informational assistant and cannot provide medical diagnoses, treatment plans, or prescriptions. "
    "If you have specific clinical concerns or questions regarding your prenatal care, "
    "we strongly encourage you to consult your obstetrician, midwife, or primary care provider."
)


class BaseLLMService(Protocol):
    """Protocol establishing the interface contract for current mock and future production LLMs."""

    def generate_response(
        self,
        message: str,
        patient_context: dict[str, Any] | None = None,
    ) -> str:
        """Generate an AI response string from the given input prompt and optional patient context."""
        ...


class MockLLMService:
    """Mock LLM implementation returning safe, non-diagnostic canned informational responses."""

    def __init__(self, default_response: str = STANDARD_DISCLAIMER_RESPONSE) -> None:
        self.default_response = default_response

    def generate_response(
        self,
        message: str,
        patient_context: dict[str, Any] | None = None,
    ) -> str:
        """Produce safe informational text without making external network or AI API calls."""
        logger.debug("Generating mock LLM response for incoming message length=%d", len(message))
        return self.default_response
