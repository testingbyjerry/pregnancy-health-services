import re
from typing import Any


def normalize_text(text: str | None) -> str:
    """Normalize text: lowercase, remove non-alphanumeric punctuation, collapse whitespaces."""
    if not text:
        return ""
    # Convert to lowercase
    lowered = text.lower()
    # Replace punctuation with spaces to avoid joined words
    cleaned = re.sub(r"[^\w\s]", " ", lowered)
    # Collapse multiple whitespace characters into single space
    return " ".join(cleaned.split())


class SafetyMatcher:
    """Deterministic evaluation matching engine for textual phrases and numeric metrics."""

    @classmethod
    def match_phrase(cls, text: str, phrase: str) -> bool:
        """Check if phrase appears in text with word boundary considerations."""
        norm_text = normalize_text(text)
        norm_phrase = normalize_text(phrase)
        if not norm_text or not norm_phrase:
            return False

        # Use regex with word boundaries to avoid false positives (e.g., 'die' inside 'diet')
        pattern = r"\b" + re.escape(norm_phrase) + r"\b"
        return bool(re.search(pattern, norm_text))

    @classmethod
    def match_phrase_any(cls, text: str, phrases: list[str]) -> tuple[bool, str | None]:
        """Return (True, matched_phrase) if any of the configured phrases match the text."""
        for phrase in phrases:
            if cls.match_phrase(text, phrase):
                return True, phrase
        return False, None

    @classmethod
    def match_phrase_all_groups(
        cls, text: str, groups: list[dict[str, Any]]
    ) -> tuple[bool, list[str]]:
        """Return (True, [matched_phrases]) if EVERY group has at least one matching phrase."""
        matched_phrases: list[str] = []
        for group in groups:
            phrases = group.get("phrases", [])
            matched, phrase = cls.match_phrase_any(text, phrases)
            if not matched or phrase is None:
                return False, []
            matched_phrases.append(phrase)

        return True, matched_phrases

    @classmethod
    def match_numeric_vitals(
        cls,
        vitals: dict[str, float | None],
        conditions: list[dict[str, Any]],
        operator_mode: str = "any",
    ) -> tuple[bool, str | None]:
        """Evaluate numeric thresholds against supplied vitals dictionary."""
        matched_reasons: list[str] = []

        for cond in conditions:
            metric = cond.get("metric")
            op = cond.get("operator")
            threshold = cond.get("threshold")

            if not metric or not op or threshold is None:
                continue

            val = vitals.get(metric)
            if val is None or not isinstance(val, (int, float)):
                continue

            # Compare value against threshold
            triggered = False
            if op == ">=" and val >= threshold:
                triggered = True
            elif op == ">" and val > threshold:
                triggered = True
            elif op == "<=" and val <= threshold:
                triggered = True
            elif op == "<" and val < threshold:
                triggered = True
            elif op == "==" and val == threshold:
                triggered = True

            if triggered:
                matched_reasons.append(f"{metric} ({val}) {op} {threshold}")

        if operator_mode == "all":
            if len(matched_reasons) == len(conditions) and len(conditions) > 0:
                return True, "; ".join(matched_reasons)
            return False, None
        else:  # 'any'
            if matched_reasons:
                return True, "; ".join(matched_reasons)
            return False, None
