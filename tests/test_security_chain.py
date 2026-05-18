"""Tests for composed security risk classification."""

from corecoder.safety.risk_classifier import RiskClassifier


def test_risk_classifier_marks_prompt_injection_high():
    classifier = RiskClassifier()

    decision = classifier.classify(
        tool="bash",
        arguments={"command": "pytest -q"},
        untrusted_injection_detected=True,
    )

    assert decision.allowed is False
    assert decision.risk_level == "high"
    assert "prompt injection" in decision.reason.lower()


def test_risk_classifier_marks_critical_command():
    classifier = RiskClassifier()

    decision = classifier.classify(tool="bash", arguments={"command": "rm -rf /"})

    assert decision.allowed is False
    assert decision.risk_level == "critical"
