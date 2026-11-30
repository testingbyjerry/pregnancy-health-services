"""Unit tests for ChatService enforcing strict safety-first triage and Mock LLM isolation."""

from unittest.mock import MagicMock

from sqlalchemy.orm import Session

from app.models.escalation import Escalation
from app.schemas.chat import ChatRequest, VitalsInput
from app.services.chat_service import ChatService
from app.services.mock_llm import MockLLMService
from app.services.safety_engine import SafetyEngine


def test_safety_first_blocks_llm_invocation_on_trigger(db_session: Session):
    """CRITICAL TEST: Proves Mock LLM is called zero times when a safety rule triggers."""
    mock_llm = MockLLMService()
    mock_llm.generate_response = MagicMock(return_value="Should not be called")

    chat_service = ChatService(
        safety_engine=SafetyEngine(),
        llm_service=mock_llm,
    )

    request = ChatRequest(
        message="I have severe bleeding right now.",
    )

    response = chat_service.process_chat(request=request, db=db_session)

    # 1. Verify response structure
    assert response.status == "escalated"
    assert response.escalation_required is True
    assert response.response is None
    assert response.escalation_id is not None
    assert len(response.triggered_rules) >= 1
    assert any(r.rule_id == "RULE_HEAVY_BLEEDING" for r in response.triggered_rules)

    # 2. CRITICAL PROOF: Mock LLM was called exactly ZERO times
    mock_llm.generate_response.assert_not_called()

    # 3. Verify persistent escalation record was created in the database
    escalation = db_session.get(Escalation, response.escalation_id)
    assert escalation is not None
    assert escalation.status == "open"
    assert escalation.rule_id == "RULE_HEAVY_BLEEDING"


def test_normal_message_invokes_mock_llm_without_escalation(db_session: Session):
    """Proves Mock LLM is invoked when message is safe, and no escalation record is created."""
    mock_llm = MockLLMService()
    mock_llm.generate_response = MagicMock(return_value="Safe maternal wellness advice.")

    chat_service = ChatService(
        safety_engine=SafetyEngine(),
        llm_service=mock_llm,
    )

    request = ChatRequest(
        message="What are safe exercises during the second trimester?",
    )

    response = chat_service.process_chat(request=request, db=db_session)

    # 1. Verify response
    assert response.status == "answered"
    assert response.escalation_required is False
    assert response.response == "Safe maternal wellness advice."
    assert response.escalation_id is None
    assert response.triggered_rules == []

    # 2. Verify LLM was called once
    mock_llm.generate_response.assert_called_once_with(
        message="What are safe exercises during the second trimester?"
    )

    # 3. Verify no escalations exist in database
    escalations = db_session.query(Escalation).all()
    assert len(escalations) == 0


def test_vitals_crisis_triggers_escalation_and_blocks_llm(db_session: Session):
    """Proves vital sign crisis blocks LLM and creates an escalation case."""
    mock_llm = MockLLMService()
    mock_llm.generate_response = MagicMock()

    chat_service = ChatService(
        safety_engine=SafetyEngine(),
        llm_service=mock_llm,
    )

    request = ChatRequest(
        message="Here are my vitals from this morning.",
        vitals=VitalsInput(systolic_bp=165.0, diastolic_bp=100.0),
    )

    response = chat_service.process_chat(request=request, db=db_session)

    assert response.status == "escalated"
    assert response.escalation_required is True
    assert response.response is None
    assert response.escalation_id is not None
    assert any(r.rule_id == "RULE_HYPERTENSION_CRISIS" for r in response.triggered_rules)

    mock_llm.generate_response.assert_not_called()
