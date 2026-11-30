import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["Chat"])
logger = logging.getLogger(__name__)


@router.post(
    "",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit Patient Conversational Message",
    description=(
        "Processes patient messages and optional vital signs through a strict safety-first triage pipeline. "
        "If any safety rules trigger, the message is immediately escalated for human clinical review and the "
        "mock LLM is never invoked. If no safety rules trigger, a safe, non-diagnostic informational response is returned."
    ),
    responses={
        200: {
            "description": "Message evaluated and either answered or escalated.",
        },
        400: {"description": "Validation error in message or vital sign parameters."},
        500: {"description": "Internal server processing failure."},
    },
)
def submit_chat_message(
    request: ChatRequest,
    db: Session = Depends(get_db),
) -> ChatResponse:
    """Submit a conversational query for safety-first evaluation and response generation."""
    chat_service = ChatService()
    try:
        return chat_service.process_chat(request=request, db=db)
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        ) from val_err
    except Exception as exc:
        logger.error("Unexpected failure during chat processing: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while evaluating your message. Please try again or seek medical assistance.",
        ) from exc
