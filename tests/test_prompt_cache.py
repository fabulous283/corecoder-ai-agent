"""Tests for prompt and project cache support."""

from pathlib import Path

from corecoder.cache.project_cache import ProjectCache
from corecoder.cache.prompt_cache import PromptCache


def test_prompt_cache_hash_is_stable():
    cache = PromptCache()

    first = cache.stable_entry("system", "hello world")
    second = cache.stable_entry("system", "hello world")

    assert first.cache_key == second.cache_key
    assert first.estimated_tokens == second.estimated_tokens


def test_prompt_cache_summary_counts_stable_tokens():
    cache = PromptCache()
    cache.stable_entry("system", "hello world")
    cache.stable_entry("tools", "tool schema")

    summary = cache.summary()

    assert summary["stable_entries"] == 2
    assert summary["stable_prompt_tokens"] > 0
    assert summary["cacheable_prompt_hash"]


def test_project_cache_detects_python_project(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Demo\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "corecoder").mkdir()

    cache = ProjectCache(root=tmp_path, cache_root=tmp_path / ".cache")
    summary = cache.refresh()

    assert summary.language == "python"
    assert "pyproject.toml" in summary.dependency_files
    assert "tests" in summary.test_dirs
    assert cache.is_stale() is False


def test_project_cache_invalidates_when_key_file_changes(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text("[project]\nname='demo'\n", encoding="utf-8")
    cache = ProjectCache(root=tmp_path, cache_root=tmp_path / ".cache")
    cache.refresh()

    pyproject.write_text("[project]\nname='changed'\n", encoding="utf-8")

    assert cache.is_stale() is True
