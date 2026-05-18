"""Human approval primitives for medium/high-risk tool calls."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ApprovalRequest:
    tool: str
    arguments: dict[str, Any]
    category: str
    risk_level: str
    reason: str


@dataclass
class ApprovalDecision:
    approved: bool
    reason: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


ApprovalCallback = Callable[[ApprovalRequest], ApprovalDecision | bool]


def normalize_decision(value: ApprovalDecision | bool | None) -> ApprovalDecision:
    if isinstance(value, ApprovalDecision):
        return value
    if value is True:
        return ApprovalDecision(True, "approved")
    return ApprovalDecision(False, "rejected")
