"""Tests for redacting sensitive data before saving sessions."""

import json
from pathlib import Path
import uuid

import corecoder.session as session
from corecoder.session import load_session, save_session


def _local_tmp() -> Path:
    path = Path(".manual-test") / f"session-{uuid.uuid4().hex}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def test_save_session_redacts_api_keys(monkeypatch):
    tmp_path = _local_tmp()
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path)
    monkeypatch.setenv("CORECODER_SESSION_REDACTION", "true")
    secret = "sk-testsecret1234567890"

    save_session([{"role": "tool", "content": f"OPENAI_API_KEY={secret}"}], "test", "redacted")

    raw = (tmp_path / "redacted.json").read_text(encoding="utf-8")
    assert secret not in raw
    assert "[REDACTED]" in raw

    messages, _ = load_session("redacted")
    assert secret not in json.dumps(messages)


def test_save_session_can_store_tool_output_summary_only(monkeypatch):
    tmp_path = _local_tmp()
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path)
    monkeypatch.setenv("CORECODER_SESSION_REDACTION", "true")
    monkeypatch.setenv("CORECODER_SAVE_TOOL_OUTPUTS", "summary")
    long_output = "line\n" * 500

    save_session([{"role": "tool", "content": long_output}], "test", "summary")

    raw = (tmp_path / "summary.json").read_text(encoding="utf-8")
    assert len(raw) < len(long_output)
    assert "truncated" in raw


def test_save_session_can_drop_tool_outputs(monkeypatch):
    tmp_path = _local_tmp()
    monkeypatch.setattr(session, "SESSIONS_DIR", tmp_path)
    monkeypatch.setenv("CORECODER_SAVE_TOOL_OUTPUTS", "off")

    save_session([{"role": "tool", "content": "secret tool output"}], "test", "off")

    raw = (tmp_path / "off.json").read_text(encoding="utf-8")
    assert "secret tool output" not in raw
    assert "[tool output omitted" in raw
