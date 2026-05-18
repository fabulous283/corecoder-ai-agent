"""Tests for structured tool results and run tracing."""

import json

from corecoder.agent import Agent
from corecoder.llm import LLMResponse, ToolCall
from corecoder.runtime import RunTrace, ToolResult, list_runs, export_run
from corecoder.tools.base import Tool


class EchoTool(Tool):
    name = "echo_tool"
    description = "Echo text"
    parameters = {
        "type": "object",
        "properties": {"text": {"type": "string"}},
        "required": ["text"],
    }

    def execute(self, text: str) -> str:
        return f"echo:{text}"


class WriteLikeTool(EchoTool):
    name = "write_like"
    mutates_files = True


class FakeLLM:
    model = "fake"
    total_prompt_tokens = 0
    total_completion_tokens = 0
    estimated_cost = None

    def __init__(self, responses):
        self.responses = list(responses)

    def chat(self, *args, **kwargs):
        return self.responses.pop(0)


def test_tool_result_wraps_legacy_string():
    result = ToolResult.from_value("hello", duration_ms=12)

    assert result.ok is True
    assert result.content == "hello"
    assert result.duration_ms == 12
    assert result.to_model_content() == "hello"


def test_run_trace_writes_jsonl(tmp_path):
    trace = RunTrace(root=tmp_path, enabled=True)
    trace.record("tool_call", tool="echo_tool", arguments={"text": "hi"})

    path = trace.path
    lines = path.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["type"] == "tool_call"
    assert payload["run_id"] == trace.run_id


def test_agent_exec_tool_returns_structured_error(tmp_path, monkeypatch):
    monkeypatch.setenv("CORECODER_HOME", str(tmp_path / "home"))
    agent = Agent(llm=FakeLLM([]), tools=[EchoTool()])
    tc = ToolCall(id="tc1", name="echo_tool", arguments={"text": "ok", "extra": 1})

    result = agent._exec_tool(tc)

    assert result.ok is False
    assert "bad arguments" in result.content.lower()
    assert result.risk_level in {"low", "medium"}


def test_agent_chat_records_current_trace(tmp_path, monkeypatch):
    monkeypatch.setenv("CORECODER_HOME", str(tmp_path / "home"))
    llm = FakeLLM([
        LLMResponse(
            tool_calls=[ToolCall(id="tc1", name="echo_tool", arguments={"text": "hi"})]
        ),
        LLMResponse(content="done"),
    ])
    agent = Agent(llm=llm, tools=[EchoTool()])

    response = agent.chat("say hi")

    assert response == "done"
    assert agent.current_trace is not None
    summary = agent.current_trace.summary()
    assert summary["tool_calls"] == 1
    assert summary["tool_results"] == 1
    assert list_runs(root=tmp_path / "home")
    assert "echo_tool" in export_run(agent.current_trace.run_id, root=tmp_path / "home")


def test_agent_records_selected_skills_trace(tmp_path, monkeypatch):
    monkeypatch.setenv("CORECODER_HOME", str(tmp_path / "home"))
    llm = FakeLLM([LLMResponse(content="done")])
    agent = Agent(llm=llm, tools=[EchoTool()])

    agent.chat("帮我修复 traceback 报错")

    events = agent.current_trace.events()
    selected = [e for e in events if e["type"] == "selected_skills"]
    assert selected
    assert selected[0]["skills"][0]["name"] == "bug_fix"


def test_parallel_executor_serializes_mutating_tools(monkeypatch, tmp_path):
    monkeypatch.setenv("CORECODER_HOME", str(tmp_path / "home"))
    agent = Agent(llm=FakeLLM([]), tools=[EchoTool(), WriteLikeTool()])
    calls = [
        ToolCall(id="1", name="echo_tool", arguments={"text": "a"}),
        ToolCall(id="2", name="write_like", arguments={"text": "b"}),
    ]

    results = agent._exec_tools_parallel(calls)

    assert [r.ok for r in results] == [True, True]
    assert results[1].metadata["tool"] == "write_like"
