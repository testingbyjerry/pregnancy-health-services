import logging

from sqlalchemy.orm import Session

from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    TriggeredRuleInfo,
)
from app.services.escalation_service import EscalationService
from app.services.mock_llm import BaseLLMService, MockLLMService
from app.services.safety_engine import SafetyEngine, SafetyEvaluationResult

logger = logging.getLogger(__name__)


class ChatService:
    """Strict safety-first conversational service.

    Architecturally guarantees that the Mock LLM is never invoked if any safety rule triggers.
    """

    def __init__(
        self,
        safety_engine: SafetyEngine | None = None,
        llm_service: BaseLLMService | None = None,
        escalation_service: EscalationService | None = None,
    ) -> None:
        self.safety_engine = safety_engine or SafetyEngine()
        self.llm_service = llm_service or MockLLMService()
        self.escalation_service = escalation_service or EscalationService()

    def process_chat(self, request: ChatRequest, db: Session) -> ChatResponse:
        """Execute strict safety-first triage and response generation sequence."""
        # Step 1: Normalize incoming message and vitals
        clean_message = request.message.strip()
        vitals_dict: dict[str, float | None] = {}
        if request.vitals:
            vitals_dict = {
                "systolic_bp": request.vitals.systolic_bp,
                "diastolic_bp": request.vitals.diastolic_bp,
                "weight": request.vitals.weight,
            }

        # Step 2: Evaluate safety rules BEFORE any LLM consideration
        evaluation: SafetyEvaluationResult = self.safety_engine.evaluate(
            message=clean_message,
            vitals=vitals_dict,
        )

        # Step 3 & 4A: Escalation branch
        if evaluation.escalation_required:
            logger.warning(
                "Message triggered %d safety rules. Routing directly to human escalation without LLM invocation.",
                len(evaluation.triggered_rules),
            )

            # Persist persistent triage escalation record
            escalation = self.escalation_service.create_escalation(
                patient_id=request.patient_id,
                message=clean_message,
                evaluation_result=evaluation,
                db=db,
            )

            triggered_info = [
                TriggeredRuleInfo(
                    rule_id=r.rule_id,
                    rule_name=r.rule_name,
                    severity=r.severity,
                    category=r.category,
                    reason=r.reason,
                    explanation=r.explanation,
                )
                for r in evaluation.triggered_rules
            ]

            return ChatResponse(
                status="escalated",
                response=None,
                escalation_required=True,
                escalation_id=escalation.id,
                triggered_rules=triggered_info,
                message=(
                    "Your message has been escalated for clinical human review. "
                    "If you are experiencing an acute medical emergency, please call emergency services immediately."
                ),
            )

        # Step 4B: Non-escalated branch — Only now may the mock LLM be invoked
        logger.debug("No safety rules triggered. Invoking mock LLM service.")
        ai_response = self.llm_service.generate_response(message=clean_message)

        return ChatResponse(
            status="answered",
            response=ai_response,
            escalation_required=False,
            escalation_id=None,
            triggered_rules=[],
            message="Response generated successfully.",
        )
