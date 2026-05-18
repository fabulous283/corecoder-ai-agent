"""Session persistence - save and resume conversations.

Claude Code maintains session state via QueryEngine (1295 lines).
CoreCoder distills this to: JSON dump of messages + model config.
"""

import json
import os
import re
import time
from pathlib import Path

from .safety.redaction import redact_secrets

SESSIONS_DIR = Path.home() / ".corecoder" / "sessions"
_SAFE_SESSION_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _normalize_session_id(session_id: str | None) -> str:
    if not session_id:
        return f"session_{int(time.time())}"

    name = session_id.strip().replace("\\", "/").split("/")[-1]
    name = _SAFE_SESSION_RE.sub("-", name).strip(".-_")
    return name or f"session_{int(time.time())}"


def _session_path(session_id: str) -> Path:
    path = (SESSIONS_DIR / f"{_normalize_session_id(session_id)}.json").resolve()
    root = SESSIONS_DIR.resolve()
    if root != path.parent:
        raise ValueError("Invalid session id")
    return path


def _summarize_tool_output(content: str, limit: int = 1200) -> str:
    if len(content) <= limit:
        return content
    head = content[:800]
    tail = content[-300:]
    return f"{head}\n\n... truncated for session save ({len(content)} chars total) ...\n\n{tail}"


def sanitize_messages_for_session(messages: list[dict]) -> list[dict]:
    """Apply local persistence policy before writing messages to disk."""
    redaction_enabled = os.getenv("CORECODER_SESSION_REDACTION", "true").lower() != "false"
    tool_output_policy = os.getenv("CORECODER_SAVE_TOOL_OUTPUTS", "summary").lower()
    sanitized: list[dict] = []
    for message in messages:
        item = dict(message)
        content = item.get("content")
        if item.get("role") == "tool" and isinstance(content, str):
            if tool_output_policy == "off":
                content = "[tool output omitted by session policy]"
            elif tool_output_policy == "summary":
                content = _summarize_tool_output(content)
        if redaction_enabled and isinstance(content, str):
            content = redact_secrets(content)
        item["content"] = content
        sanitized.append(item)
    return sanitized


def save_session(messages: list[dict], model: str, session_id: str | None = None) -> str:
    """Save conversation to disk. Returns the session ID."""
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

    session_id = _normalize_session_id(session_id)

    data = {
        "id": session_id,
        "model": model,
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "messages": sanitize_messages_for_session(messages),
    }

    path = _session_path(session_id)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    return session_id


def load_session(session_id: str) -> tuple[list[dict], str] | None:
    """Load a saved session. Returns (messages, model) or None."""
    path = _session_path(session_id)
    if not path.exists():
        return None

    data = json.loads(path.read_text())
    return data["messages"], data["model"]


def list_sessions() -> list[dict]:
    """List available sessions, newest first."""
    if not SESSIONS_DIR.exists():
        return []

    sessions = []
    for f in sorted(SESSIONS_DIR.glob("*.json"), reverse=True):
        try:
            data = json.loads(f.read_text())
            # grab first user message as preview
            preview = ""
            for m in data.get("messages", []):
                if m.get("role") == "user" and m.get("content"):
                    preview = m["content"][:80]
                    break
            sessions.append({
                "id": data.get("id", f.stem),
                "model": data.get("model", "?"),
                "saved_at": data.get("saved_at", "?"),
                "preview": preview,
            })
        except (json.JSONDecodeError, KeyError):
            continue

    return sessions[:20]  # cap at 20
