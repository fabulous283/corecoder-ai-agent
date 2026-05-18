"""Token counting with optional tiktoken support and stable fallback."""

from __future__ import annotations

import json
import os
from typing import Any


class TokenCounter:
    def __init__(self, model: str = "gpt-4o", mode: str | None = None):
        self.model = model
        self.mode = mode or os.getenv("CORECODER_CONTEXT_COUNTER", "auto")
        self.backend = "approx"
        self._encoding = None
        if self.mode in {"auto", "tiktoken"}:
            try:
                import tiktoken

                try:
                    self._encoding = tiktoken.encoding_for_model(model)
                except Exception:
                    self._encoding = tiktoken.get_encoding("cl100k_base")
                self.backend = "tiktoken"
            except Exception:
                if self.mode == "tiktoken":
                    self.backend = "approx"

    def count_text(self, text: str) -> int:
        if not text:
            return 0
        if self._encoding is not None:
            return len(self._encoding.encode(text))
        # Stable mixed Chinese/code fallback, deliberately conservative.
        return max(1, len(text) // 3)

    def count_messages(self, messages: list[dict[str, Any]]) -> int:
        total = 0
        for message in messages:
            total += 4
            for key, value in message.items():
                if value is None:
                    continue
                if isinstance(value, str):
                    total += self.count_text(value)
                else:
                    total += self.count_text(json.dumps(value, ensure_ascii=False, default=str))
        return total

    def count_tool_schemas(self, tools: list[dict[str, Any]]) -> int:
        return self.count_text(json.dumps(tools, ensure_ascii=False, default=str))
