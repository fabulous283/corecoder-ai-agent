"""Role policies for controlled sub-agents."""

from __future__ import annotations

from ..tools.base import Tool


ROLE_TOOL_ALLOWLIST = {
    "planner": set(),
    "researcher": {"read_file", "grep", "glob", "read_artifact", "search_artifact", "list_artifacts"},
    "coder": {"read_file", "grep", "glob", "edit_file", "write_file", "read_artifact"},
    "reviewer": {"read_file", "grep", "glob", "bash", "read_artifact", "search_artifact", "list_artifacts"},
}


def tools_for_role(role: str, tools: list[Tool], allowed_tools: list[str] | None = None) -> list[Tool]:
    if role not in ROLE_TOOL_ALLOWLIST:
        raise ValueError(f"invalid role: {role}")
    allowed = set(ROLE_TOOL_ALLOWLIST[role])
    if allowed_tools:
        allowed &= set(allowed_tools)
    return [tool for tool in tools if tool.name in allowed and tool.name != "agent"]
