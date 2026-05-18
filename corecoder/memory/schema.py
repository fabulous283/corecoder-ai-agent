"""Memory schema."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Literal


MemoryType = Literal[
    "user_preference",
    "project_context",
    "test_command",
    "bug_fix_experience",
    "tool_usage_experience",
    "task_state",
]


@dataclass
class MemoryItem:
    type: MemoryType
    content: str
    source: str
    tags: list[str] = field(default_factory=list)
    id: str = field(default_factory=lambda: "mem_" + uuid.uuid4().hex[:12])
    created_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%S"))
    score: float = 1.0

    def to_dict(self):
        return asdict(self)
