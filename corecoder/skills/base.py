"""Skill model."""

from dataclasses import dataclass, field
import time


@dataclass
class Skill:
    name: str
    title: str
    description: str
    when_to_use: str
    tools: list[str]
    prompt: str
    examples: list[str] = field(default_factory=list)
    risk_policy: str = "default"
    metadata: dict = field(default_factory=dict)
    lessons: list[str] = field(default_factory=list)
    updated_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%S"))
