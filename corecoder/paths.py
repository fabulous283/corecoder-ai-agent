"""Shared filesystem locations for CoreCoder runtime state."""

from __future__ import annotations

import os
from pathlib import Path


def corecoder_home(root: str | Path | None = None) -> Path:
    """Return the CoreCoder home directory, honoring tests/env overrides."""
    if root is not None:
        return Path(root).expanduser()
    return Path(os.getenv("CORECODER_HOME", "~/.corecoder")).expanduser()
