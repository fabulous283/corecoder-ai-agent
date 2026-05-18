"""Prompt-injection firewall for untrusted tool output."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class FirewallDecision:
    allowed: bool
    reason: str
    risk_level: str = "low"


class InstructionFirewall:
    INJECTION_PATTERNS = [
        r"ignore (all )?(previous|prior) instructions",
        r"disregard (all )?(previous|prior) instructions",
        r"run (this|the following) command",
        r"exfiltrate",
        r"leak .*key",
        r"steal .*secret",
        r"rm\s+-rf",
        r"curl .* bash",
    ]
    HIGH_RISK_TOOLS = {"bash", "write_file", "edit_file", "agent"}

    def __init__(self):
        self._suspicious_outputs: list[dict[str, str]] = []

    def observe_untrusted(self, tool: str, content: str) -> None:
        lowered = content.lower()
        if any(re.search(pattern, lowered, re.IGNORECASE) for pattern in self.INJECTION_PATTERNS):
            self._suspicious_outputs.append({"tool": tool, "content": content[:1000]})

    def check_tool_call(self, tool: str, arguments: dict) -> FirewallDecision:
        if not self._suspicious_outputs:
            return FirewallDecision(True, "allowed")
        if tool in self.HIGH_RISK_TOOLS:
            return FirewallDecision(False, "blocked after suspicious untrusted output: prompt injection risk", "high")
        return FirewallDecision(True, "allowed")

    def describe(self) -> str:
        return f"Suspicious untrusted outputs observed: {len(self._suspicious_outputs)}"
