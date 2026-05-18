"""Built-in skill registry."""

from __future__ import annotations

from .base import Skill
from .lessons import SkillLessonStore


def load_skills(lesson_store: SkillLessonStore | None = None) -> list[Skill]:
    lesson_store = lesson_store or SkillLessonStore()
    skills = [
        Skill(
            name="bug_fix",
            title="Bug Fix",
            description="Locate and fix reported errors, failing tests, and tracebacks.",
            when_to_use="Use when the user asks to fix a bug, error, traceback, or failed test.",
            tools=["read_file", "grep", "glob", "edit_file", "bash"],
            prompt="Read or reproduce the failure first, locate the code, make the smallest fix, then run relevant tests.",
            examples=["fix this traceback", "help me fix this error"],
        ),
        Skill(
            name="refactor",
            title="Refactor",
            description="Clean up or restructure code while preserving behavior.",
            when_to_use="Use when the user mentions refactor, clean up, or reorganize code.",
            tools=["read_file", "grep", "glob", "edit_file", "bash"],
            prompt="Understand current behavior and tests first, refactor in small steps, avoid unrelated changes, then run tests.",
        ),
        Skill(
            name="test_runner",
            title="Test Runner",
            description="Run, analyze, and fix test-related tasks.",
            when_to_use="Use when the user mentions tests, pytest, unittest, or failing tests.",
            tools=["bash", "read_file", "grep"],
            prompt="Prefer the project's existing test command, preserve concise failure summaries, and read full artifacts when needed.",
        ),
        Skill(
            name="code_analysis",
            title="Code Analysis",
            description="Explain code, analyze modules, and locate implementations.",
            when_to_use="Use when the user asks to explain, analyze, or understand code.",
            tools=["read_file", "grep", "glob"],
            prompt="Ground the answer in source code facts, find entry points and call relationships, then give a concise analysis.",
        ),
        Skill(
            name="project_summary",
            title="Project Summary",
            description="Summarize project structure, technology stack, and architecture.",
            when_to_use="Use when the user asks for a project, structure, architecture, or summary overview.",
            tools=["glob", "read_file", "grep"],
            prompt="Read README, dependency files, and the directory structure first, then summarize core module responsibilities.",
        ),
    ]
    for skill in skills:
        skill.lessons = [lesson.content for lesson in lesson_store.get(skill.name)]
    return skills
