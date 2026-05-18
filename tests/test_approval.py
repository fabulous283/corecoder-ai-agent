"""Tests for approval-aware command safety."""

from corecoder.agent import Agent
from corecoder.llm import ToolCall
from corecoder.safety.approval import ApprovalDecision, ApprovalRequest
from corecoder.safety.policy import CommandPolicy
from corecoder.tools.bash import BashTool


class FakeLLM:
    model = "fake"
    total_prompt_tokens = 0
    total_completion_tokens = 0
    estimated_cost = None


def test_command_policy_requires_approval_for_install_in_strict():
    decision = CommandPolicy(approval_policy="strict").evaluate("pip install pytest")

    assert decision.allowed is False
    assert decision.requires_approval is True
    assert decision.category == "install"


def test_command_policy_blocks_critical_without_approval():
    decision = CommandPolicy(approval_policy="strict").evaluate("rm -rf /")

    assert decision.allowed is False
    assert decision.requires_approval is False
    assert decision.category == "destructive"


def test_agent_rejects_approval_required_command_without_callback(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CORECODER_HOME", str(tmp_path / "home"))
    agent = Agent(llm=FakeLLM(), tools=[BashTool()])

    result = agent._exec_tool(ToolCall(id="t", name="bash", arguments={"command": "pip install pytest"}))

    assert result.ok is False
    assert "approval required" in result.content.lower()
    audit = (tmp_path / "home" / "audit.log").read_text(encoding="utf-8")
    assert "approval_rejected" in audit


def test_agent_allows_approval_required_command_when_callback_approves(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CORECODER_HOME", str(tmp_path / "home"))

    requests: list[ApprovalRequest] = []

    def approve(req: ApprovalRequest) -> ApprovalDecision:
        requests.append(req)
        return ApprovalDecision(approved=True, reason="test approved")

    agent = Agent(llm=FakeLLM(), tools=[BashTool()], approval_callback=approve)
    result = agent._exec_tool(ToolCall(id="t", name="bash", arguments={"command": "echo approved > approval.txt"}))

    assert result.ok is True
    assert requests and requests[0].category == "write"
    assert (tmp_path / "approval.txt").read_text(encoding="utf-8").strip() == "approved"
    audit = (tmp_path / "home" / "audit.log").read_text(encoding="utf-8")
    assert "approval_approved" in audit
