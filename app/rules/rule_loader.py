import json
import logging
from pathlib import Path
from typing import Any

from app.rules.rule_validator import RuleConfigError, RuleValidator

logger = logging.getLogger(__name__)

DEFAULT_RULES_FILE = Path(__file__).parent / "safety_rules.json"


class RuleLoader:
    """Loads and validates safety rules from an external JSON file."""

    def __init__(self, file_path: Path | str | None = None) -> None:
        self.file_path = Path(file_path or DEFAULT_RULES_FILE)
        self._cached_rules: list[dict[str, Any]] | None = None

    def load_rules(self, force_reload: bool = False) -> list[dict[str, Any]]:
        """Load and validate rules from disk. Caches results in memory."""
        if self._cached_rules is not None and not force_reload:
            return self._cached_rules

        if not self.file_path.exists():
            raise RuleConfigError(f"Safety rules configuration file not found: {self.file_path}")

        try:
            with open(self.file_path, encoding="utf-8") as f:
                raw_data = json.load(f)
        except json.JSONDecodeError as exc:
            raise RuleConfigError(f"Invalid JSON in safety rules file: {exc}") from exc

        validated = RuleValidator.validate_config(raw_data)
        self._cached_rules = validated
        logger.info(
            "Successfully loaded and validated %d safety rules from %s",
            len(validated),
            self.file_path,
        )
        return self._cached_rules

    def get_active_rules(self) -> list[dict[str, Any]]:
        """Return only rules that are currently enabled."""
        rules = self.load_rules()
        return [r for r in rules if r.get("enabled", True)]


_rule_loader: RuleLoader | None = None


def get_rule_loader() -> RuleLoader:
    """Retrieve or initialize the application-wide RuleLoader singleton."""
    global _rule_loader
    if _rule_loader is None:
        _rule_loader = RuleLoader()
    return _rule_loader
