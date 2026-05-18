"""Tests for skill routing and memory/reflection."""

from corecoder.memory.reflection import Reflection
from corecoder.memory.schema import MemoryItem
from corecoder.memory.store import MemoryStore
from corecoder.skills.registry import load_skills
from corecoder.skills.router import SkillRouter
from corecoder.skills.lessons import SkillLessonStore


def test_skill_router_routes_common_intents():
    router = SkillRouter(load_skills())

    assert router.route("帮我修复这个 traceback 报错")[0].name == "bug_fix"
    assert router.route("please refactor and clean this module")[0].name == "refactor"
    assert router.route("run pytest for this project")[0].name == "test_runner"
    assert router.route("分析一下这段代码")[0].name == "code_analysis"
    assert router.route("总结项目架构")[0].name == "project_summary"


def test_skill_router_explains_route():
    router = SkillRouter(load_skills())

    result = router.route_explained("帮我修复这个 traceback 报错")[0]

    assert result.skill.name == "bug_fix"
    assert result.score > 0
    assert "traceback" in result.matched_keywords
    assert "matched" in result.reason


def test_memory_store_add_search_and_clear(tmp_path):
    store = MemoryStore(path=tmp_path / "memory.jsonl")
    item = MemoryItem(
        type="test_command",
        content="Use python -m pytest -q",
        source="manual",
        tags=["pytest"],
    )

    store.add(item)

    assert store.recent(1)[0].content == "Use python -m pytest -q"
    assert store.search("pytest")[0].type == "test_command"
    store.clear()
    assert store.recent() == []


def test_reflection_extracts_reusable_memories():
    reflection = Reflection()
    memories = reflection.extract_memories(
        user_input="修复 bug",
        final_response="Fixed ImportError and ran python -m pytest -q successfully",
        trace_events=[
            {"type": "tool_result", "tool": "bash", "content": "python -m pytest -q\nFAILED then fixed"},
            {"type": "tool_result", "tool": "edit_file", "changed_files": ["corecoder/agent.py"]},
        ],
    )

    types = {m.type for m in memories}
    assert "test_command" in types
    assert "bug_fix_experience" in types


def test_skill_lesson_store_dedupes_and_limits(tmp_path):
    store = SkillLessonStore(path=tmp_path / "lessons.jsonl", lesson_limit=2)

    store.add("bug_fix", "Check traceback before editing", source="run1")
    store.add("bug_fix", "Check traceback before editing", source="run1")
    store.add("bug_fix", "Run pytest after editing", source="run2")
    store.add("bug_fix", "Read file before edit", source="run3")

    lessons = store.get("bug_fix")
    assert len(lessons) == 2
    assert lessons[-1].content == "Read file before edit"


def test_reflection_can_extract_skill_lessons():
    reflection = Reflection()

    lessons = reflection.extract_skill_lessons(
        selected_skills=["bug_fix"],
        trace_events=[
            {"type": "tool_result", "tool": "bash", "content": "ImportError fixed"},
            {"type": "tool_result", "tool": "edit_file", "changed_files": ["corecoder/agent.py"]},
        ],
    )

    assert lessons
    assert lessons[0].skill_name == "bug_fix"


def test_memory_retrieval_prefers_relevant_items(tmp_path):
    store = MemoryStore(path=tmp_path / "memory.jsonl")
    store.add(MemoryItem(type="project_context", content="This project uses pytest", source="test"))
    store.add(MemoryItem(type="user_preference", content="Answer in Chinese", source="test"))

    results = store.search("pytest")

    assert results[0].content == "This project uses pytest"
