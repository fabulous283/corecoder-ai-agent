"""Secret redaction helpers."""

from __future__ import annotations

import os
import re


SECRET_ENV_MARKERS = ("KEY", "TOKEN", "SECRET", "PASSWORD")


def sanitized_env() -> dict[str, str]:
    return {
        key: value
        for key, value in os.environ.items()
        if not any(marker in key.upper() for marker in SECRET_ENV_MARKERS)
    }


def redact_secrets(text: str) -> str:
    patterns = [
        r"sk-[A-Za-z0-9_\-]{10,}",
        r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?[^'\"\s]+",
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
    ]
    redacted = text
    for pattern in patterns:
        redacted = re.sub(pattern, "[REDACTED]", redacted, flags=re.DOTALL)
    for key, value in os.environ.items():
        if value and len(value) >= 8 and any(marker in key.upper() for marker in SECRET_ENV_MARKERS):
            redacted = redacted.replace(value, "[REDACTED]")
    return redacted
