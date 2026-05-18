"""Composed risk classification for tool calls."""

from __future__ import annotations

from typing import Any

from .policy import CommandPolicy, PolicyDecision


class RiskClassifier:
    """Classify tool-call risk using deterministic local rules.

    This gives the safety layer one stable place to combine command risk,
    prompt-injection state, and later LLM-based risk review.
    """

    def __init__(self, command_policy: CommandPolicy | None = None):
        self.command_policy = command_policy or CommandPolicy()

    def classify(
        self,
        *,
        tool: str,
        arguments: dict[str, Any],
        untrusted_injection_detected: bool = False,
    ) -> PolicyDecision:
        if untrusted_injection_detected and tool in {"bash", "write_file", "edit_file", "agent"}:
            return PolicyDecision(
                False,
                "prompt injection risk before high-risk tool call",
                "high",
                "prompt_injection",
            )

        if tool == "bash":
            return self.command_policy.evaluate(str(arguments.get("command", "")))

        if tool in {"write_file", "edit_file"}:
            return PolicyDecision(True, "write tool requires workspace policy", "medium", "write")

        return PolicyDecision(True, "allowed", "low", "read_only")
