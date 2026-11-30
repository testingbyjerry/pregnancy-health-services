import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.rules.rule_loader import RuleLoader, get_rule_loader
from app.services.safety_matcher import SafetyMatcher

logger = logging.getLogger(__name__)

SEVERITY_RANKS = {
    "critical": 4,
    "high": 3,
    "moderate": 2,
    "low": 1,
}


@dataclass
class TriggeredRule:
    """Detailed record of a single safety rule violation."""

    rule_id: str
    rule_name: str
    severity: str
    category: str
    reason: str
    explanation: str


@dataclass
class SafetyEvaluationResult:
    """Aggregate result from safety rule evaluation."""

    escalation_required: bool
    triggered_rules: list[TriggeredRule] = field(default_factory=list)
    highest_severity: str | None = None
    evaluation_timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def primary_rule(self) -> TriggeredRule | None:
        """Return the highest priority triggered rule."""
        if not self.triggered_rules:
            return None
        # Sort by severity rank descending
        return sorted(
            self.triggered_rules,
            key=lambda r: SEVERITY_RANKS.get(r.severity, 0),
            reverse=True,
        )[0]


class SafetyEngine:
    """Deterministic, clinical-triage safety engine evaluating messages and vitals."""

    def __init__(self, rule_loader: RuleLoader | None = None) -> None:
        self.rule_loader = rule_loader or get_rule_loader()

    def evaluate(
        self,
        message: str | None,
        vitals: dict[str, float | None] | None = None,
    ) -> SafetyEvaluationResult:
        """Evaluate incoming text and optional vital signs against all enabled rules."""
        active_rules = self.rule_loader.get_active_rules()
        triggered_rules: list[TriggeredRule] = []
        clean_text = message or ""
        vitals_dict = vitals or {}

        for rule in active_rules:
            rule_id = rule["id"]
            rule_name = rule["name"]
            severity = rule["severity"]
            category = rule["category"]
            match_type = rule["match_type"]
            conditions = rule.get("conditions", {})
            explanation = rule.get("explanation", "")

            matched = False
            reason = ""

            if match_type == "phrase_any":
                phrases = conditions.get("phrases", [])
                matched, matched_phrase = SafetyMatcher.match_phrase_any(clean_text, phrases)
                if matched and matched_phrase:
                    reason = f"Detected phrase: '{matched_phrase}'"

            elif match_type == "phrase_all_groups":
                groups = conditions.get("groups", [])
                matched, matched_phrases = SafetyMatcher.match_phrase_all_groups(clean_text, groups)
                if matched:
                    reason = f"Detected symptom cluster: {', '.join(matched_phrases)}"

            elif match_type == "numeric_vitals":
                vital_conditions = conditions.get("vitals", [])
                operator_mode = conditions.get("vitals_operator", "any")
                matched, vital_reason = SafetyMatcher.match_numeric_vitals(
                    vitals=vitals_dict,
                    conditions=vital_conditions,
                    operator_mode=operator_mode,
                )
                if matched and vital_reason:
                    reason = f"Vital sign threshold breach: {vital_reason}"

            if matched:
                logger.warning("Safety rule '%s' triggered. Severity: %s", rule_id, severity)
                triggered_rules.append(
                    TriggeredRule(
                        rule_id=rule_id,
                        rule_name=rule_name,
                        severity=severity,
                        category=category,
                        reason=reason,
                        explanation=explanation,
                    )
                )

        escalation_required = len(triggered_rules) > 0
        highest_severity: str | None = None
        if escalation_required:
            highest_severity = max(
                (r.severity for r in triggered_rules),
                key=lambda s: SEVERITY_RANKS.get(s, 0),
            )

        return SafetyEvaluationResult(
            escalation_required=escalation_required,
            triggered_rules=triggered_rules,
            highest_severity=highest_severity,
            evaluation_timestamp=datetime.now(UTC),
        )
