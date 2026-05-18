"""External storage for large tool outputs."""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..paths import corecoder_home


@dataclass
class Artifact:
    artifact_id: str
    path: Path
    metadata: dict[str, Any]


class ArtifactStore:
    def __init__(self, root: str | Path | None = None):
        base = Path(root) if root is not None else corecoder_home() / "artifacts"
        self.root = base.expanduser()

    def write(self, content: str, metadata: dict[str, Any] | None = None) -> Artifact:
        artifact_id = time.strftime("artifact_%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:8]
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / f"{artifact_id}.txt"
        meta_path = self.root / f"{artifact_id}.json"
        metadata = {"created_at": time.strftime("%Y-%m-%dT%H:%M:%S"), **(metadata or {})}
        path.write_text(content, encoding="utf-8", errors="replace")
        meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        return Artifact(artifact_id=artifact_id, path=path, metadata=metadata)

    def read(self, artifact_id: str) -> str:
        path = self._path_for(artifact_id)
        if not path.exists():
            return f"Error: artifact not found: {artifact_id}"
        return path.read_text(encoding="utf-8", errors="replace")

    def search(self, artifact_id: str, keyword: str) -> str:
        content = self.read(artifact_id)
        if content.startswith("Error:"):
            return content
        hits = [
            f"{idx}: {line}"
            for idx, line in enumerate(content.splitlines(), 1)
            if keyword.lower() in line.lower()
        ]
        return "\n".join(hits[:100]) if hits else "No matches found."

    def list(self) -> list[Artifact]:
        if not self.root.exists():
            return []
        artifacts = []
        for path in sorted(self.root.glob("artifact_*.txt"), key=lambda p: p.stat().st_mtime, reverse=True):
            meta_path = path.with_suffix(".json")
            metadata = {}
            if meta_path.exists():
                try:
                    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    metadata = {}
            artifacts.append(Artifact(path.stem, path, metadata))
        return artifacts

    def _path_for(self, artifact_id: str) -> Path:
        safe = Path(artifact_id).name
        return self.root / f"{safe}.txt"
