"""Tests for explicit tool-call JSON parse errors."""

from corecoder.agent import Agent
from corecoder.llm import ToolCall
from corecoder.tools.write import WriteFileTool
from pathlib import Path
import uuid


class FakeLLM:
    model = "fake"
    total_prompt_tokens = 0
    total_completion_tokens = 0
    estimated_cost = None


def test_parse_error_tool_call_is_not_executed(monkeypatch):
    tmp_path = Path(".manual-test") / f"parse-{uuid.uuid4().hex}"
    tmp_path.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CORECODER_HOME", str(tmp_path / "home"))
    agent = Agent(llm=FakeLLM(), tools=[WriteFileTool()])
    target = tmp_path / "should_not_exist.txt"

    result = agent._exec_tool(
        ToolCall(
            id="bad-json",
            name="write_file",
            arguments={},
            raw_arguments='{"file_path": "should_not_exist.txt", "content": "x"',
            parse_error="Expecting ',' delimiter",
        )
    )

    assert result.ok is False
    assert "invalid json" in result.content.lower()
    assert not target.exists()
    assert any(e["type"] == "tool_call_parse_error" for e in agent.current_trace.events())


def test_llm_parser_marks_invalid_tool_arguments():
    from corecoder.llm import parse_tool_arguments

    args, error = parse_tool_arguments('{"file_path": "x"')

    assert args == {}
    assert error
