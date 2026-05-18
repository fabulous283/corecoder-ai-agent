"""Rule-based reflection and memory extraction."""

from __future__ import annotations

import re

from .schema import MemoryItem
from ..skills.lessons import SkillLesson


class Reflection:
    TEST_RE = re.compile(r"((?:python\s+-m\s+)?pytest(?:\s+[-\w./]+)*|unittest(?:\s+[-\w./]+)*)", re.I)

    def extract_memories(
        self,
        *,
        user_input: str,
        final_response: str,
        trace_events: list[dict],
    ) -> list[MemoryItem]:
        text = "\n".join([user_input, final_response] + [str(e.get("content", "")) for e in trace_events])
        memories: list[MemoryItem] = []

        test_match = self.TEST_RE.search(text)
        if test_match:
            memories.append(
                MemoryItem(
                    type="test_command",
                    content=f"Project test command observed: {test_match.group(1)}",
                    source="reflection",
                    tags=["test", "pytest"],
                )
            )

        if any(word in text.lower() for word in ["fixed", "修复", "traceback", "error", "failed", "importerror"]):
            files = []
            for event in trace_events:
                files.extend(event.get("changed_files") or [])
            target = f" Files touched: {', '.join(sorted(set(files)))}." if files else ""
            memories.append(
                MemoryItem(
                    type="bug_fix_experience",
                    content=f"Bug fix experience: inspect the failing output, make a minimal edit, then rerun tests.{target}",
                    source="reflection",
                    tags=["bug_fix"],
                )
            )

        if "以后" in user_input or "prefer" in user_input.lower():
            memories.append(
                MemoryItem(
                    type="user_preference",
                    content=user_input,
                    source="reflection",
                    tags=["preference"],
                )
            )

        return memories[:3]

    def extract_skill_lessons(
        self,
        *,
        selected_skills: list[str],
        trace_events: list[dict],
        run_id: str | None = None,
    ) -> list[SkillLesson]:
        if not selected_skills:
            return []
        text = "\n".join(str(e.get("content", "")) for e in trace_events)
        lowered = text.lower()
        lessons: list[SkillLesson] = []
        if "bug_fix" in selected_skills and any(w in lowered for w in ["fixed", "修复", "importerror", "traceback", "failed"]):
            lessons.append(
                SkillLesson(
                    skill_name="bug_fix",
                    content="Inspect failing output first, make a minimal edit, then rerun relevant tests.",
                    source="reflection",
                    created_at="",
                    run_id=run_id,
                )
            )
        if "test_runner" in selected_skills and "pytest" in lowered:
            lessons.append(
                SkillLesson(
                    skill_name="test_runner",
                    content="Preserve concise failure summaries and store long pytest output as artifacts.",
                    source="reflection",
                    created_at="",
                    run_id=run_id,
                )
            )
        return lessons[:3]
