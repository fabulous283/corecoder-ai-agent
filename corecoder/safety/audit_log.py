"""Security audit logging."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ..paths import corecoder_home


class AuditLog:
    def __init__(self, root: str | Path | None = None):
        self.path = corecoder_home(root) / "audit.log"

    def record(self, event: str, **payload: Any) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "event": event,
            **payload,
        }
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
