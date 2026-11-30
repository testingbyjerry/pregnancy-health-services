from typing import Any

VALID_SEVERITIES = {"critical", "high", "moderate", "low"}
VALID_MATCH_TYPES = {"phrase_any", "phrase_all_groups", "numeric_vitals"}
VALID_NUMERIC_OPERATORS = {">=", ">", "<=", "<", "=="}
VALID_VITALS_METRICS = {"systolic_bp", "diastolic_bp", "weight"}


class RuleConfigError(Exception):
    """Raised when safety rules configuration fails structural or semantic validation."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class RuleValidator:
    """Validates external JSON safety rule configurations against strict schema requirements."""

    @classmethod
    def validate_config(cls, data: dict[str, Any]) -> list[dict[str, Any]]:
        """Validate entire configuration document and return list of verified rule definitions."""
        if not isinstance(data, dict):
            raise RuleConfigError("Root configuration must be a JSON object.")

        rules = data.get("rules")
        if not isinstance(rules, list):
            raise RuleConfigError("Configuration must contain a 'rules' list.")

        seen_ids: set[str] = set()
        validated_rules: list[dict[str, Any]] = []

        for idx, rule in enumerate(rules):
            if not isinstance(rule, dict):
                raise RuleConfigError(f"Rule at index {idx} must be a JSON object.")

            rule_id = rule.get("id")
            if not rule_id or not isinstance(rule_id, str):
                raise RuleConfigError(f"Rule at index {idx} is missing a non-empty string 'id'.")

            rule_id = rule_id.strip()
            if rule_id in seen_ids:
                raise RuleConfigError(f"Duplicate rule id detected: '{rule_id}'.")
            seen_ids.add(rule_id)

            cls._validate_single_rule(rule_id, rule)
            validated_rules.append(rule)

        return validated_rules

    @classmethod
    def _validate_single_rule(cls, rule_id: str, rule: dict[str, Any]) -> None:
        """Validate an individual rule's required fields and conditions."""
        name = rule.get("name")
        if not name or not isinstance(name, str):
            raise RuleConfigError(f"Rule '{rule_id}' is missing a valid string 'name'.")

        severity = rule.get("severity")
        if severity not in VALID_SEVERITIES:
            raise RuleConfigError(
                f"Rule '{rule_id}' has invalid severity '{severity}'. "
                f"Must be one of: {sorted(VALID_SEVERITIES)}"
            )

        match_type = rule.get("match_type")
        if match_type not in VALID_MATCH_TYPES:
            raise RuleConfigError(
                f"Rule '{rule_id}' has invalid match_type '{match_type}'. "
                f"Must be one of: {sorted(VALID_MATCH_TYPES)}"
            )

        if not isinstance(rule.get("enabled", True), bool):
            raise RuleConfigError(f"Rule '{rule_id}' 'enabled' attribute must be boolean.")

        conditions = rule.get("conditions")
        if not isinstance(conditions, dict):
            raise RuleConfigError(f"Rule '{rule_id}' is missing a 'conditions' dictionary.")

        if match_type == "phrase_any":
            phrases = conditions.get("phrases")
            if not isinstance(phrases, list) or not phrases:
                raise RuleConfigError(
                    f"Rule '{rule_id}' with match_type 'phrase_any' must contain a non-empty 'phrases' list."
                )
            for p in phrases:
                if not isinstance(p, str) or not p.strip():
                    raise RuleConfigError(
                        f"Rule '{rule_id}' contains an invalid or empty phrase entry."
                    )

        elif match_type == "phrase_all_groups":
            groups = conditions.get("groups")
            if not isinstance(groups, list) or len(groups) < 2:
                raise RuleConfigError(
                    f"Rule '{rule_id}' with match_type 'phrase_all_groups' must specify at least 2 groups."
                )
            for g_idx, group in enumerate(groups):
                if not isinstance(group, dict):
                    raise RuleConfigError(
                        f"Rule '{rule_id}' group at index {g_idx} must be a dict."
                    )
                g_phrases = group.get("phrases")
                if not isinstance(g_phrases, list) or not g_phrases:
                    raise RuleConfigError(
                        f"Rule '{rule_id}' group '{group.get('group_name', g_idx)}' must contain non-empty 'phrases'."
                    )

        elif match_type == "numeric_vitals":
            vitals = conditions.get("vitals")
            if not isinstance(vitals, list) or not vitals:
                raise RuleConfigError(
                    f"Rule '{rule_id}' with match_type 'numeric_vitals' must contain a 'vitals' list."
                )
            for v_idx, v in enumerate(vitals):
                metric = v.get("metric")
                op = v.get("operator")
                threshold = v.get("threshold")

                if metric not in VALID_VITALS_METRICS:
                    raise RuleConfigError(
                        f"Rule '{rule_id}' vital condition {v_idx} has invalid metric '{metric}'."
                    )
                if op not in VALID_NUMERIC_OPERATORS:
                    raise RuleConfigError(
                        f"Rule '{rule_id}' vital condition {v_idx} has invalid operator '{op}'."
                    )
                if not isinstance(threshold, (int, float)):
                    raise RuleConfigError(
                        f"Rule '{rule_id}' vital condition {v_idx} threshold must be numeric."
                    )
