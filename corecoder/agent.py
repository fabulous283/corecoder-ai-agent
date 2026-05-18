"""Core agent loop.

This is the heart of CoreCoder.  The pattern is simple:

    user message -> LLM (with tools) -> tool calls? -> execute -> loop
                                      -> text reply? -> return to user

It keeps looping until the LLM responds with plain text (no tool calls),
which means it's done working and ready to report back.
"""

import concurrent.futures
import os
import time
from .llm import LLM
from .tools import ALL_TOOLS
from .tools.base import Tool
from .tools.agent import AgentTool
from .prompt import system_prompt
from .context import ContextManager
from .runtime import RunTrace, ToolResult
from .safety import (
    ApprovalRequest,
    AuditLog,
    CommandPolicy,
    InstructionFirewall,
    RiskClassifier,
    WorkspacePolicy,
)
from .safety.approval import ApprovalCallback, normalize_decision
from .skills import SkillRouter, load_skills
from .skills.router import render_skills
from .skills.lessons import SkillLessonStore
from .memory import MemoryStore, Reflection
from .cache import PromptCache, ProjectCache


class Agent:
    def __init__(
        self,
        llm: LLM,
        tools: list[Tool] | None = None,
        max_context_tokens: int = 128_000,
        max_rounds: int = 50,
        approval_callback: ApprovalCallback | None = None,
    ):
        self.llm = llm
        self.tools = tools if tools is not None else ALL_TOOLS
        self._tool_map = {t.name: t for t in self.tools}
        self.messages: list[dict] = []
        self.context = ContextManager(max_tokens=max_context_tokens)
        self.max_rounds = max_rounds
        self._system = system_prompt(self.tools)
        self.current_trace: RunTrace | None = None
        self.workspace_policy = WorkspacePolicy()
        self.command_policy = CommandPolicy()
        self.risk_classifier = RiskClassifier(self.command_policy)
        self.firewall = InstructionFirewall()
        self.audit_log = AuditLog()
        self.approval_callback = approval_callback
        self.skill_lesson_store = SkillLessonStore()
        self.skills = load_skills(self.skill_lesson_store)
        self.skill_router = SkillRouter(self.skills)
        self.memory_store = MemoryStore()
        self.reflection = Reflection()
        self.prompt_cache = PromptCache()
        self.project_cache = ProjectCache()
        self._turn_context = ""
        self.last_selected_skills = []

        # wire up sub-agent capability
        for t in self.tools:
            if isinstance(t, AgentTool):
                t._parent_agent = self

    def _full_messages(self) -> list[dict]:
        system = self._system
        if self._turn_context:
            system += "\n\n" + self._turn_context
        self.prompt_cache.stable_entry("system", self._system)
        self.prompt_cache.stable_entry("tools", str(self._tool_schemas()))
        if self._turn_context:
            self.prompt_cache.stable_entry("turn_context", self._turn_context)
        return [{"role": "system", "content": system}] + self.messages

    def _tool_schemas(self) -> list[dict]:
        return [t.schema() for t in self.tools]

    def chat(self, user_input: str, on_token=None, on_tool=None) -> str:
        """Process one user message. May involve multiple LLM/tool rounds."""
        self.current_trace = RunTrace(enabled=os.getenv("CORECODER_TRACE_ENABLED", "true").lower() != "false")
        self.current_trace.record("user_message", content=user_input)
        self._turn_context = self._build_turn_context(user_input)
        self.messages.append({"role": "user", "content": user_input})
        self.context.maybe_compress(self.messages, self.llm)

        for _ in range(self.max_rounds):
            resp = self.llm.chat(
                messages=self._full_messages(),
                tools=self._tool_schemas(),
                on_token=on_token,
            )
            self.current_trace.record(
                "model_response",
                content=resp.content,
                tool_calls=[tc.__dict__ for tc in resp.tool_calls],
                prompt_tokens=resp.prompt_tokens,
                completion_tokens=resp.completion_tokens,
            )

            # no tool calls -> LLM is done, return text
            if not resp.tool_calls:
                self.messages.append(resp.message)
                self._reflect_if_enabled(user_input, resp.content)
                return resp.content

            # tool calls -> execute (parallel when multiple, like Claude Code's
            # StreamingToolExecutor which runs independent tools concurrently)
            self.messages.append(resp.message)

            if len(resp.tool_calls) == 1:
                tc = resp.tool_calls[0]
                if on_tool:
                    on_tool(tc.name, tc.arguments)
                result = self._exec_tool(tc)
                self.messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result.to_model_content(),
                })
            else:
                # parallel execution for multiple tool calls
                results = self._exec_tools_parallel(resp.tool_calls, on_tool)
                for tc, result in zip(resp.tool_calls, results):
                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result.to_model_content(),
                    })

            # compress if tool outputs are big
            self.context.maybe_compress(self.messages, self.llm)

        final = "(reached maximum tool-call rounds)"
        self._reflect_if_enabled(user_input, final)
        return final

    def _build_turn_context(self, user_input: str) -> str:
        parts = []
        if os.getenv("CORECODER_SKILLS_ENABLED", "true").lower() != "false":
            self.last_selected_skills = self.skill_router.route_explained(user_input)
            if self.current_trace:
                self.current_trace.record(
                    "selected_skills",
                    skills=[
                        {
                            "name": result.skill.name,
                            "score": result.score,
                            "matched_keywords": result.matched_keywords,
                            "reason": result.reason,
                        }
                        for result in self.last_selected_skills
                    ],
                )
            parts.append(render_skills([result.skill for result in self.last_selected_skills]))
        if os.getenv("CORECODER_MEMORY_ENABLED", "true").lower() != "false":
            memories = self.memory_store.search(user_input, limit=5)
            if memories:
                parts.append("# Relevant Memories\n" + "\n".join(f"- {m.content}" for m in memories))
        return "\n\n".join(part for part in parts if part)

    def _reflect_if_enabled(self, user_input: str, final_response: str) -> None:
        if os.getenv("CORECODER_MEMORY_ENABLED", "true").lower() == "false":
            return
        if not self.current_trace:
            return
        memories = self.reflection.extract_memories(
            user_input=user_input,
            final_response=final_response,
            trace_events=self.current_trace.events(),
        )
        self.memory_store.add_many(memories)
        if os.getenv("CORECODER_SKILL_EVOLUTION_ENABLED", "true").lower() != "false":
            lessons = self.reflection.extract_skill_lessons(
                selected_skills=[result.skill.name for result in self.last_selected_skills],
                trace_events=self.current_trace.events(),
                run_id=self.current_trace.run_id,
            )
            for lesson in lessons:
                self.skill_lesson_store.add(
                    lesson.skill_name,
                    lesson.content,
                    source=lesson.source,
                    run_id=lesson.run_id,
                )

    def _exec_tool(self, tc) -> ToolResult:
        """Execute a single tool call, returning a structured result."""
        trace = self.current_trace
        if trace is None:
            self.current_trace = RunTrace(
                enabled=os.getenv("CORECODER_TRACE_ENABLED", "true").lower() != "false"
            )
            trace = self.current_trace
        if getattr(tc, "parse_error", ""):
            return self._tool_call_parse_error(tc)
        tool = self._tool_map.get(tc.name)
        if tool is None:
            result = ToolResult(False, f"Error: unknown tool '{tc.name}'", metadata={"tool": tc.name})
            if trace:
                trace.record("tool_result", tool=tc.name, **result.to_dict())
            return result
        if trace:
            trace.record("tool_call", tool=tc.name, arguments=tc.arguments, risk_level=tool.risk_level)
        arg_error = tool.validate_args(tc.arguments)
        if arg_error:
            result = ToolResult(
                False,
                f"Error: bad arguments for {tc.name}: {arg_error}",
                metadata={"tool": tc.name},
                risk_level=tool.risk_level,
            )
            if trace:
                trace.record("tool_result", tool=tc.name, **result.to_dict())
            return result
        safety = self._check_safety(tc.name, tc.arguments)
        if safety is not None:
            if trace:
                trace.record("tool_result", tool=tc.name, **safety.to_dict())
            return safety
        start = time.perf_counter()
        try:
            before_changed = self._changed_files_snapshot()
            exec_arguments = dict(tc.arguments)
            approved = bool(exec_arguments.pop("_approved", False))
            if approved and hasattr(tool, "_approved_once"):
                tool._approved_once = True
            value = tool.execute(**exec_arguments)
            duration_ms = int((time.perf_counter() - start) * 1000)
            after_changed = self._changed_files_snapshot()
            changed_files = sorted(after_changed - before_changed)
            result = ToolResult.from_value(
                value,
                duration_ms=duration_ms,
                metadata={"tool": tc.name},
                risk_level=tool.risk_level,
                changed_files=changed_files,
            )
            if tc.name == "bash" and result.content.lower().startswith("blocked: approval required"):
                result.ok = False
        except TypeError as e:
            result = ToolResult(False, f"Error: bad arguments for {tc.name}: {e}", metadata={"tool": tc.name})
        except Exception as e:
            result = ToolResult(False, f"Error executing {tc.name}: {e}", metadata={"tool": tc.name})
        if trace:
            trace.record("tool_result", tool=tc.name, **result.to_dict())
        if tc.name in {"read_file", "grep", "bash"}:
            self.firewall.observe_untrusted(tc.name, result.content)
        return result

    def _tool_call_parse_error(self, tc) -> ToolResult:
        message = (
            "Error: invalid JSON in tool call arguments. "
            "Please retry with valid JSON matching the tool schema."
        )
        result = ToolResult(
            False,
            message,
            metadata={
                "tool": tc.name,
                "tool_call_id": tc.id,
                "parse_error": tc.parse_error,
                "raw_arguments": tc.raw_arguments,
            },
            risk_level="medium",
        )
        if self.current_trace:
            self.current_trace.record(
                "tool_call_parse_error",
                tool=tc.name,
                tool_call_id=tc.id,
                parse_error=tc.parse_error,
                raw_arguments=tc.raw_arguments,
                risk_level="medium",
            )
            self.current_trace.record("tool_result", tool=tc.name, **result.to_dict())
        self.audit_log.record(
            "blocked",
            tool=tc.name,
            arguments={"raw_arguments": tc.raw_arguments},
            reason=f"invalid tool-call JSON: {tc.parse_error}",
            risk_level="medium",
        )
        return result

    @staticmethod
    def _changed_files_snapshot() -> set[str]:
        try:
            from .tools.edit import _changed_files

            return set(_changed_files)
        except Exception:
            return set()

    def _check_safety(self, tool_name: str, arguments: dict) -> ToolResult | None:
        firewall_decision = self.firewall.check_tool_call(tool_name, arguments)
        risk_decision = self.risk_classifier.classify(
            tool=tool_name,
            arguments=arguments,
            untrusted_injection_detected=not firewall_decision.allowed,
        )
        if not risk_decision.allowed and not risk_decision.requires_approval:
            self.audit_log.record(
                "blocked",
                tool=tool_name,
                arguments=arguments,
                reason=risk_decision.reason,
                risk_level=risk_decision.risk_level,
                category=risk_decision.category,
            )
            return ToolResult(
                False,
                f"Blocked: {risk_decision.reason}",
                metadata={"tool": tool_name, "reason": risk_decision.reason},
                risk_level=risk_decision.risk_level,
            )
        if not firewall_decision.allowed:
            self.audit_log.record(
                "blocked",
                tool=tool_name,
                arguments=arguments,
                reason=firewall_decision.reason,
                risk_level=firewall_decision.risk_level,
            )
            return ToolResult(
                False,
                f"Blocked: {firewall_decision.reason}",
                metadata={"tool": tool_name, "reason": firewall_decision.reason},
                risk_level=firewall_decision.risk_level,
            )

        path_arg = None
        operation = "read"
        if tool_name in {"read_file"}:
            path_arg = arguments.get("file_path")
        elif tool_name in {"write_file", "edit_file"}:
            path_arg = arguments.get("file_path")
            operation = "write"
        elif tool_name in {"grep", "glob"}:
            path_arg = arguments.get("path", ".")
        if path_arg is not None:
            decision = self.workspace_policy.check_path(path_arg, operation=operation)
            if not decision.allowed and not decision.requires_approval:
                self.audit_log.record(
                    "blocked",
                    tool=tool_name,
                    arguments=arguments,
                    reason=decision.reason,
                    risk_level=decision.risk_level,
                )
                return ToolResult(
                    False,
                    f"Blocked: {decision.reason}",
                    metadata={"tool": tool_name, "reason": decision.reason},
                    risk_level=decision.risk_level,
                )

        if tool_name == "bash":
            decision = self.command_policy.evaluate(arguments.get("command", ""))
            if decision.requires_approval:
                request = ApprovalRequest(
                    tool=tool_name,
                    arguments=arguments,
                    category=decision.category,
                    risk_level=decision.risk_level,
                    reason=decision.reason,
                )
                approval = normalize_decision(
                    self.approval_callback(request) if self.approval_callback else None
                )
                event = "approval_approved" if approval.approved else "approval_rejected"
                self.audit_log.record(
                    event,
                    tool=tool_name,
                    arguments=arguments,
                    reason=approval.reason or decision.reason,
                    risk_level=decision.risk_level,
                    category=decision.category,
                )
                if self.current_trace:
                    self.current_trace.record(
                        "approval_decision",
                        tool=tool_name,
                        approved=approval.approved,
                        reason=approval.reason or decision.reason,
                        risk_level=decision.risk_level,
                        category=decision.category,
                    )
                if not approval.approved:
                    return ToolResult(
                        False,
                        f"Approval required and rejected: {decision.reason}",
                        metadata={"tool": tool_name, "category": decision.category},
                        risk_level=decision.risk_level,
                    )
                arguments["_approved"] = True
            if not decision.allowed and not decision.requires_approval:
                self.audit_log.record(
                    "blocked",
                    tool=tool_name,
                    arguments=arguments,
                    reason=decision.reason,
                    risk_level=decision.risk_level,
                    category=decision.category,
                )
                return ToolResult(
                    False,
                    f"Blocked: {decision.reason}\nCommand: {arguments.get('command', '')}",
                    metadata={"tool": tool_name, "category": decision.category},
                    risk_level=decision.risk_level,
                )
        return None

    def _exec_tools_parallel(self, tool_calls, on_tool=None) -> list[ToolResult]:
        """Run multiple tool calls concurrently using threads.

        This is inspired by Claude Code's StreamingToolExecutor which starts
        executing tools while the model is still generating.  We simplify to:
        when the model returns N tool calls at once, run them in parallel.
        """
        for tc in tool_calls:
            if on_tool:
                on_tool(tc.name, tc.arguments)

        if any(self._tool_map.get(tc.name) and self._tool_map[tc.name].mutates_files for tc in tool_calls):
            return [self._exec_tool(tc) for tc in tool_calls]

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(self._exec_tool, tc) for tc in tool_calls]
            return [f.result() for f in futures]

    def reset(self):
        """Clear conversation history."""
        self.messages.clear()
