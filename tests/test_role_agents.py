"""Tests for role-based sub-agent policies."""

from corecoder.agents.roles import tools_for_role
from corecoder.tools.agent import AgentTool
from corecoder.tools.bash import BashTool
from corecoder.tools.edit import EditFileTool
from corecoder.tools.grep import GrepTool
from corecoder.tools.read import ReadFileTool
from corecoder.tools.write import WriteFileTool


class FakeParent:
    llm = None

    def __init__(self):
        self.context = type("Context", (), {"max_tokens": 1000})()
        self.tools = [ReadFileTool(), GrepTool(), EditFileTool(), WriteFileTool(), BashTool(), AgentTool()]


def test_tools_for_researcher_are_read_only():
    names = {tool.name for tool in tools_for_role("researcher", FakeParent().tools)}

    assert {"read_file", "grep"}.issubset(names)
    assert "edit_file" not in names
    assert "write_file" not in names
    assert "bash" not in names


def test_tools_for_coder_include_edit_but_no_agent():
    names = {tool.name for tool in tools_for_role("coder", FakeParent().tools)}

    assert "edit_file" in names
    assert "write_file" in names
    assert "agent" not in names


def test_agent_tool_schema_supports_role_and_limits():
    schema = AgentTool().schema()["function"]["parameters"]["properties"]

    assert "role" in schema
    assert "allowed_tools" in schema
    assert "max_rounds" in schema


def test_agent_tool_rejects_invalid_role():
    tool = AgentTool()
    tool._parent_agent = FakeParent()

    result = tool.execute(role="hacker", task="do things")

    assert "invalid role" in result.lower()


def test_sub_agent_report_is_structured_on_initialization_error():
    tool = AgentTool()

    result = tool.execute(role="researcher", task="inspect")

    assert "Sub Agent Report" in result
    assert "Role" in result
    assert "Error" in result
