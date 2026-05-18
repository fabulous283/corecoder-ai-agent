"""Local prompt cache metadata and stable prompt hashing."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from ..token_counter import TokenCounter


@dataclass
class PromptCacheEntry:
    name: str
    cache_key: str
    estimated_tokens: int


class PromptCache:
    def __init__(self, counter: TokenCounter | None = None):
        self.counter = counter or TokenCounter()
        self._entries: dict[str, PromptCacheEntry] = {}

    def stable_entry(self, name: str, content: str) -> PromptCacheEntry:
        cache_key = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
        entry = PromptCacheEntry(
            name=name,
            cache_key=cache_key,
            estimated_tokens=self.counter.count_text(content),
        )
        self._entries[name] = entry
        return entry

    def summary(self) -> dict:
        combined = "|".join(f"{entry.name}:{entry.cache_key}" for entry in self._entries.values())
        return {
            "stable_entries": len(self._entries),
            "stable_prompt_tokens": sum(entry.estimated_tokens for entry in self._entries.values()),
            "cacheable_prompt_hash": hashlib.sha256(combined.encode("utf-8")).hexdigest()[:16] if combined else "",
            "entries": [entry.__dict__ for entry in self._entries.values()],
        }
