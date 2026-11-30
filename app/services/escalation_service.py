import logging
import math
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.escalation import Escalation
from app.repositories.escalation import EscalationRepository
from app.repositories.patient import PatientRepository
from app.schemas.escalation import EscalationItem, EscalationsListResponse
from app.services.safety_engine import SafetyEvaluationResult

logger = logging.getLogger(__name__)


class EscalationService:
    """Service managing triage case escalation creation and review queries."""

    @staticmethod
    def create_escalation(
        patient_id: int | None,
        message: str,
        evaluation_result: SafetyEvaluationResult,
        db: Session,
        message_reference: str | None = None,
    ) -> Escalation:
        """Persist a new safety escalation case in the database."""
        primary = evaluation_result.primary_rule
        if primary is None:
            raise ValueError("Cannot create an escalation without at least one triggered rule.")

        patient_repo = PatientRepository(session=db)
        escalation_repo = EscalationRepository(session=db)

        patient_fhir_id: str | None = None
        if patient_id is not None:
            patient = patient_repo.get_by_id(patient_id)
            if patient:
                patient_fhir_id = patient.fhir_id

        # Format triggered rules payload for persistence
        triggered_rules_data: list[dict[str, Any]] = [
            {
                "rule_id": r.rule_id,
                "rule_name": r.rule_name,
                "severity": r.severity,
                "category": r.category,
                "reason": r.reason,
                "explanation": r.explanation,
            }
            for r in evaluation_result.triggered_rules
        ]

        escalation = Escalation(
            patient_id=patient_id,
            patient_fhir_id=patient_fhir_id,
            message_reference=message_reference,
            message_content=message,
            rule_id=primary.rule_id,
            rule_name=primary.rule_name,
            severity=primary.severity,
            status="open",
            triggered_rules=triggered_rules_data,
            escalated_at=datetime.now(UTC),
        )

        created_escalation = escalation_repo.create(escalation, auto_commit=True)
        logger.info(
            "Created escalation case id=%d for rule_id=%s with severity=%s (total triggered rules: %d)",
            created_escalation.id,
            primary.rule_id,
            primary.severity,
            len(evaluation_result.triggered_rules),
        )
        return created_escalation

    @staticmethod
    def get_escalations(
        status: str | None,
        severity: str | None,
        page: int,
        page_size: int,
        db: Session,
    ) -> EscalationsListResponse:
        """Fetch a paginated list of clinical escalation cases with optional filtering."""
        if page < 1:
            raise ValueError("Query parameter 'page' must be greater than or equal to 1.")
        if page_size < 1 or page_size > 100:
            raise ValueError("Query parameter 'page_size' must be between 1 and 100.")

        escalation_repo = EscalationRepository(session=db)
        skip = (page - 1) * page_size

        items, total = escalation_repo.list_filtered(
            status=status,
            severity=severity,
            skip=skip,
            limit=page_size,
        )

        total_pages = math.ceil(total / page_size) if total > 0 else 0

        return EscalationsListResponse(
            items=[EscalationItem.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
