"""JSONL memory store."""

from __future__ import annotations

import json
from pathlib import Path

from ..paths import corecoder_home
from .schema import MemoryItem


class MemoryStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path is not None else corecoder_home() / "memory" / "memory.jsonl"

    def add(self, item: MemoryItem) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(item.to_dict(), ensure_ascii=False) + "\n")

    def add_many(self, items: list[MemoryItem]) -> None:
        for item in items:
            self.add(item)

    def all(self) -> list[MemoryItem]:
        if not self.path.exists():
            return []
        result = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                result.append(MemoryItem(**json.loads(line)))
            except Exception:
                continue
        return result

    def recent(self, limit: int = 10) -> list[MemoryItem]:
        return list(reversed(self.all()))[:limit]

    def search(self, query: str, limit: int = 5) -> list[MemoryItem]:
        words = [w.lower() for w in query.split() if w.strip()]
        if not words:
            return self.recent(limit)
        scored = []
        for item in self.all():
            haystack = " ".join([item.content, item.type, " ".join(item.tags)]).lower()
            score = sum(1 for word in words if word in haystack)
            if score:
                scored.append((score, item.created_at, item))
        scored.sort(key=lambda row: (row[0], row[1]), reverse=True)
        return [item for _, _, item in scored[:limit]]

    def clear(self) -> None:
        if self.path.exists():
            self.path.unlink()
