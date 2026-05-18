"""Sub-agent spawning (inspired by Claude Code's AgentTool, 1397 lines).

The idea: for complex sub-tasks, spawn an independent agent with its own
conversation history and tool access. This lets the main agent delegate
work like "go research this codebase and report back" without polluting
its own context window.

The sub-agent runs to completion and returns a text summary.
"""

from .base import Tool
from ..agents.roles import ROLE_TOOL_ALLOWLIST, tools_for_role


class AgentTool(Tool):
    name = "agent"
    description = (
        "Spawn a sub-agent to handle a complex sub-task independently. "
        "The sub-agent has its own context and tool access. Use this for: "
        "researching a codebase, implementing a multi-step change in isolation, "
        "or any task that would benefit from a fresh context window."
    )
    parameters = {
        "type": "object",
        "properties": {
            "role": {
                "type": "string",
                "description": "Sub-agent role: planner, researcher, coder, or reviewer",
                "enum": ["planner", "researcher", "coder", "reviewer"],
            },
            "task": {
                "type": "string",
                "description": "What the sub-agent should accomplish",
            },
            "allowed_tools": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Optional extra restriction on tools allowed for this sub-agent",
            },
            "max_rounds": {
                "type": "integer",
                "description": "Maximum tool-call rounds for the sub-agent",
            },
        },
        "required": ["task"],
    }

    # set by Agent.__init__ after construction
    _parent_agent = None

    def execute(
        self,
        task: str,
        role: str = "researcher",
        allowed_tools: list[str] | None = None,
        max_rounds: int = 10,
    ) -> str:
        if role not in ROLE_TOOL_ALLOWLIST:
            return _sub_agent_report(role, task, error=f"invalid role: {role}")
        if self._parent_agent is None:
            return _sub_agent_report(role, task, error="agent tool not initialized (no parent agent)")

        # import here to avoid circular dep
        from ..agent import Agent

        parent = self._parent_agent
        try:
            role_tools = tools_for_role(role, parent.tools, allowed_tools)
        except ValueError as e:
            return _sub_agent_report(role, task, error=str(e))

        sub = Agent(
            llm=parent.llm,
            tools=role_tools,
            max_context_tokens=parent.context.max_tokens,
            max_rounds=max_rounds,
        )

        try:
            result = sub.chat(task)
            # trim long results to avoid blowing up parent's context
            if len(result) > 5000:
                result = result[:4500] + "\n... (sub-agent output truncated)"
            return _sub_agent_report(
                role,
                task,
                findings=result,
                tools=[tool.name for tool in role_tools],
            )
        except Exception as e:
            return _sub_agent_report(role, task, error=str(e), tools=[tool.name for tool in role_tools])


def _sub_agent_report(
    role: str,
    task: str,
    *,
    findings: str = "",
    error: str = "",
    tools: list[str] | None = None,
) -> str:
    lines = [
        "# Sub Agent Report",
        "",
        "## Role",
        role,
        "",
        "## Task",
        task,
        "",
        "## Allowed Tools",
        ", ".join(tools or []),
        "",
        "## Findings",
        findings or "(none)",
        "",
        "## Risks",
        error or "(none)",
        "",
        "## Suggested Next Step",
        "Return control to the main agent for planning, approval, and quality checks.",
    ]
    if error:
        lines.extend(["", "## Error", error])
    return "\n".join(lines)
