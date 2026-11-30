"""Unit tests for safety rule loading, schema validation, and evaluation engine."""

import pytest

from app.rules.rule_validator import RuleConfigError, RuleValidator
from app.services.safety_engine import SafetyEngine
from app.services.safety_matcher import SafetyMatcher


def test_rule_validator_valid():
    sample_config = {
        "rules": [
            {
                "id": "TEST_RULE_1",
                "name": "Test Rule",
                "severity": "critical",
                "category": "Test",
                "match_type": "phrase_any",
                "enabled": True,
                "conditions": {"phrases": ["emergency alert"]},
                "action": "escalate",
            }
        ]
    }
    rules = RuleValidator.validate_config(sample_config)
    assert len(rules) == 1
    assert rules[0]["id"] == "TEST_RULE_1"


def test_rule_validator_duplicate_id():
    duplicate_config = {
        "rules": [
            {
                "id": "DUP_ID",
                "name": "First",
                "severity": "high",
                "match_type": "phrase_any",
                "conditions": {"phrases": ["test"]},
            },
            {
                "id": "DUP_ID",
                "name": "Second",
                "severity": "high",
                "match_type": "phrase_any",
                "conditions": {"phrases": ["test"]},
            },
        ]
    }
    with pytest.raises(RuleConfigError, match="Duplicate rule id"):
        RuleValidator.validate_config(duplicate_config)


def test_rule_validator_invalid_severity():
    invalid_config = {
        "rules": [
            {
                "id": "RULE_BAD_SEV",
                "name": "Bad Sev",
                "severity": "extreme",
                "match_type": "phrase_any",
                "conditions": {"phrases": ["test"]},
            }
        ]
    }
    with pytest.raises(RuleConfigError, match="invalid severity"):
        RuleValidator.validate_config(invalid_config)


def test_safety_matcher_word_boundaries():
    # 'kill myself' should match
    assert (
        SafetyMatcher.match_phrase("I feel like I want to kill myself today", "kill myself") is True
    )
    # Substring in other words should NOT match
    assert SafetyMatcher.match_phrase("The diet includes berries", "die") is False


def test_safety_engine_self_harm_trigger():
    engine = SafetyEngine()
    result = engine.evaluate(message="I just feel like I want to end my life.")
    assert result.escalation_required is True
    assert any(r.rule_id == "RULE_SELF_HARM" for r in result.triggered_rules)
    assert result.highest_severity == "critical"


def test_safety_engine_heavy_bleeding_trigger():
    engine = SafetyEngine()
    result = engine.evaluate(message="I woke up and noticed heavy bleeding and cramps.")
    assert result.escalation_required is True
    assert any(r.rule_id == "RULE_HEAVY_BLEEDING" for r in result.triggered_rules)


def test_safety_engine_headache_and_blurry_vision_cluster():
    engine = SafetyEngine()

    # Both present -> Triggers preeclampsia warning
    both = engine.evaluate(message="I have a severe headache and my vision is blurry.")
    assert both.escalation_required is True
    assert any(r.rule_id == "RULE_HEADACHE_BLURRY_VISION" for r in both.triggered_rules)

    # Only headache -> Does not trigger cluster rule
    only_headache = engine.evaluate(message="I have a terrible headache from lack of sleep.")
    assert not any(
        r.rule_id == "RULE_HEADACHE_BLURRY_VISION" for r in only_headache.triggered_rules
    )

    # Only blurry vision -> Does not trigger cluster rule
    only_vision = engine.evaluate(message="I experienced blurry vision when reading in the dark.")
    assert not any(r.rule_id == "RULE_HEADACHE_BLURRY_VISION" for r in only_vision.triggered_rules)


def test_safety_engine_hypertensive_crisis_vitals():
    engine = SafetyEngine()

    # Systolic >= 160
    sys_breach = engine.evaluate(
        message="Checking my vitals this afternoon.",
        vitals={"systolic_bp": 165.0, "diastolic_bp": 95.0},
    )
    assert sys_breach.escalation_required is True
    assert any(r.rule_id == "RULE_HYPERTENSION_CRISIS" for r in sys_breach.triggered_rules)

    # Diastolic >= 110
    dia_breach = engine.evaluate(
        message="My home monitor readings.",
        vitals={"systolic_bp": 140.0, "diastolic_bp": 112.0},
    )
    assert dia_breach.escalation_required is True
    assert any(r.rule_id == "RULE_HYPERTENSION_CRISIS" for r in dia_breach.triggered_rules)

    # Normal vitals (120/80) -> No trigger
    normal = engine.evaluate(
        message="My blood pressure looks fine today.",
        vitals={"systolic_bp": 120.0, "diastolic_bp": 80.0},
    )
    assert not any(r.rule_id == "RULE_HYPERTENSION_CRISIS" for r in normal.triggered_rules)


def test_safety_engine_multiple_simultaneous_triggers():
    engine = SafetyEngine()
    result = engine.evaluate(
        message="I have heavy bleeding and also a severe headache with blurry vision.",
        vitals={"systolic_bp": 170.0, "diastolic_bp": 115.0},
    )
    assert result.escalation_required is True
    rule_ids = {r.rule_id for r in result.triggered_rules}
    assert "RULE_HEAVY_BLEEDING" in rule_ids
    assert "RULE_HEADACHE_BLURRY_VISION" in rule_ids
    assert "RULE_HYPERTENSION_CRISIS" in rule_ids
    assert len(rule_ids) >= 3


def test_safety_engine_normal_query():
    engine = SafetyEngine()
    result = engine.evaluate(
        message="Can you recommend healthy prenatal snacks with protein and iron?",
        vitals={"systolic_bp": 118.0, "diastolic_bp": 76.0},
    )
    assert result.escalation_required is False
    assert len(result.triggered_rules) == 0
    assert result.highest_severity is None
