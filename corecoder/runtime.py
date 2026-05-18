"""Runtime data structures for tool results and run traces."""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .paths import corecoder_home


@dataclass
class ToolResult:
    """Structured result returned by every tool execution."""

    ok: bool
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    risk_level: str = "low"
    changed_files: list[str] = field(default_factory=list)
    duration_ms: int = 0
    artifact_id: str | None = None

    @classmethod
    def from_value(
        cls,
        value: "ToolResult | str",
        *,
        duration_ms: int = 0,
        metadata: dict[str, Any] | None = None,
        risk_level: str = "low",
        changed_files: list[str] | None = None,
        artifact_id: str | None = None,
    ) -> "ToolResult":
        if isinstance(value, ToolResult):
            if duration_ms and not value.duration_ms:
                value.duration_ms = duration_ms
            if metadata:
                value.metadata.update(metadata)
            if changed_files:
                value.changed_files = list(dict.fromkeys(value.changed_files + changed_files))
            if artifact_id and not value.artifact_id:
                value.artifact_id = artifact_id
            return value
        ok = not str(value).lower().startswith("error")
        return cls(
            ok=ok,
            content=str(value),
            metadata=metadata or {},
            risk_level=risk_level,
            changed_files=changed_files or [],
            duration_ms=duration_ms,
            artifact_id=artifact_id,
        )

    def to_model_content(self) -> str:
        if self.artifact_id:
            return f"{self.content}\n\nartifact_id: {self.artifact_id}"
        return self.content

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RunTrace:
    """Append-only JSONL trace for one user request."""

    def __init__(
        self,
        run_id: str | None = None,
        *,
        root: str | Path | None = None,
        enabled: bool = True,
    ):
        self.run_id = run_id or time.strftime("run_%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:8]
        self.enabled = enabled
        self.root = corecoder_home(root)
        self.runs_dir = self.root / "runs"
        self.path = self.runs_dir / f"{self.run_id}.jsonl"
        self._events: list[dict[str, Any]] = []
        if self.enabled:
            self.runs_dir.mkdir(parents=True, exist_ok=True)

    def record(self, event_type: str, **payload: Any) -> None:
        event = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "run_id": self.run_id,
            "type": event_type,
            **payload,
        }
        self._events.append(event)
        if not self.enabled:
            return
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")

    def events(self) -> list[dict[str, Any]]:
        if self._events:
            return list(self._events)
        if not self.path.exists():
            return []
        return [
            json.loads(line)
            for line in self.path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def summary(self) -> dict[str, Any]:
        events = self.events()
        tools = [e for e in events if e["type"] == "tool_call"]
        results = [e for e in events if e["type"] == "tool_result"]
        risks = [e for e in events if e.get("risk_level") and e.get("risk_level") != "low"]
        changed: list[str] = []
        for e in results:
            changed.extend(e.get("changed_files") or [])
        return {
            "run_id": self.run_id,
            "events": len(events),
            "tool_calls": len(tools),
            "tool_results": len(results),
            "risks": len(risks),
            "changed_files": sorted(set(changed)),
            "path": str(self.path),
        }


def list_runs(*, root: str | Path | None = None, limit: int = 20) -> list[dict[str, Any]]:
    runs_dir = corecoder_home(root) / "runs"
    if not runs_dir.exists():
        return []
    files = sorted(runs_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    runs = []
    for path in files[:limit]:
        trace = RunTrace(run_id=path.stem, root=root)
        runs.append(trace.summary())
    return runs


def export_run(run_id: str, *, root: str | Path | None = None) -> str:
    path = corecoder_home(root) / "runs" / f"{run_id}.jsonl"
    if not path.exists():
        return f"Run not found: {run_id}"
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    lines = [f"# CoreCoder Run Export: {run_id}", ""]
    for event in events:
        kind = event.get("type", "event")
        tool = event.get("tool")
        suffix = f" ({tool})" if tool else ""
        lines.append(f"## {kind}{suffix}")
        if "content" in event:
            lines.append(str(event["content"])[:2000])
        else:
            lines.append(json.dumps(event, ensure_ascii=False, indent=2, default=str))
        lines.append("")
    return "\n".join(lines).strip()
