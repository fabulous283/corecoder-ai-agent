"""Project context cache."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..paths import corecoder_home


@dataclass
class ProjectSummary:
    root: str
    language: str = "unknown"
    entry_points: list[str] = field(default_factory=list)
    dependency_files: list[str] = field(default_factory=list)
    test_dirs: list[str] = field(default_factory=list)
    signature: str = ""
    updated_at: str = ""


class ProjectCache:
    KEY_FILES = ("pyproject.toml", "package.json", "requirements.txt", "README.md", "README_CN.md")
    KEY_DIRS = ("corecoder", "src", "tests")

    def __init__(self, root: str | Path | None = None, cache_root: str | Path | None = None):
        self.root = Path(root or ".").resolve()
        self.cache_root = Path(cache_root) if cache_root is not None else corecoder_home() / "cache"
        self.path = self.cache_root / "project_summary.json"

    def refresh(self) -> ProjectSummary:
        summary = ProjectSummary(root=str(self.root))
        summary.dependency_files = [name for name in self.KEY_FILES if (self.root / name).exists()]
        summary.test_dirs = [name for name in ["tests", "test"] if (self.root / name).is_dir()]
        if "pyproject.toml" in summary.dependency_files or (self.root / "corecoder").exists():
            summary.language = "python"
        if (self.root / "corecoder" / "cli.py").exists():
            summary.entry_points.append("corecoder/cli.py")
        summary.signature = self._signature()
        summary.updated_at = time.strftime("%Y-%m-%dT%H:%M:%S")
        self.cache_root.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(asdict(summary), ensure_ascii=False, indent=2), encoding="utf-8")
        return summary

    def load(self) -> ProjectSummary | None:
        if not self.path.exists():
            return None
        try:
            return ProjectSummary(**json.loads(self.path.read_text(encoding="utf-8")))
        except Exception:
            return None

    def is_stale(self) -> bool:
        summary = self.load()
        if summary is None:
            return True
        return summary.signature != self._signature()

    def _signature(self) -> str:
        parts = []
        for name in self.KEY_FILES:
            path = self.root / name
            if path.exists():
                parts.append(f"{name}:{path.stat().st_mtime_ns}:{path.stat().st_size}")
        for name in self.KEY_DIRS:
            path = self.root / name
            if path.exists():
                parts.append(f"{name}:{path.stat().st_mtime_ns}")
        return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]
