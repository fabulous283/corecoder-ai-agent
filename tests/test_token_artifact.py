"""Tests for token counting, artifacts, and structured context compression."""

from corecoder.context import ContextManager, estimate_tokens
from corecoder.context_store.artifact_store import ArtifactStore
from corecoder.token_counter import TokenCounter
from corecoder.tools.artifact import ListArtifactsTool, ReadArtifactTool, SearchArtifactTool


def test_token_counter_fallback_counts_messages(monkeypatch):
    counter = TokenCounter(model="unknown-model", mode="approx")
    messages = [{"role": "user", "content": "hello world"}]

    assert counter.count_messages(messages) > 0
    assert counter.backend == "approx"


def test_estimate_tokens_uses_counter():
    messages = [{"role": "user", "content": "hello world"}]

    assert estimate_tokens(messages) > 0


def test_artifact_store_writes_and_searches(tmp_path):
    store = ArtifactStore(root=tmp_path)
    artifact = store.write("pytest output\nFAILED test_example\n", metadata={"tool": "bash"})

    assert artifact.artifact_id
    assert store.read(artifact.artifact_id).startswith("pytest output")
    assert store.search(artifact.artifact_id, "FAILED")
    assert store.list()


def test_artifact_tools_read_search_list(tmp_path):
    store = ArtifactStore(root=tmp_path)
    artifact = store.write("line one\nneedle line\n", metadata={"tool": "bash"})

    assert "needle" in ReadArtifactTool(store=store).execute(artifact_id=artifact.artifact_id)
    assert "needle line" in SearchArtifactTool(store=store).execute(
        artifact_id=artifact.artifact_id,
        keyword="needle",
    )
    assert artifact.artifact_id in ListArtifactsTool(store=store).execute()


def test_context_externalizes_large_tool_output(tmp_path, monkeypatch):
    monkeypatch.setenv("CORECODER_HOME", str(tmp_path / "home"))
    ctx = ContextManager(max_tokens=3000, artifact_threshold=100)
    messages = [{"role": "tool", "tool_call_id": "t1", "content": "x\n" * 300}]

    changed = ctx._externalize_tool_outputs(messages)

    assert changed is True
    assert "artifact_id:" in messages[0]["content"]
    assert (tmp_path / "home" / "artifacts").exists()


def test_structured_summary_preserves_files_and_errors():
    ctx = ContextManager(max_tokens=2000)
    summary = ctx._extract_key_info([
        {"role": "tool", "content": "Edited corecoder/agent.py\nError: bad thing"},
        {"role": "assistant", "content": "Next step: run pytest"},
    ])

    assert "files_touched" in summary
    assert "corecoder/agent.py" in summary
    assert "open_blockers" in summary
