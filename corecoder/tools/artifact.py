"""Tools for reading externalized artifacts."""

from __future__ import annotations

from .base import Tool
from ..context_store.artifact_store import ArtifactStore


class ReadArtifactTool(Tool):
    name = "read_artifact"
    description = "Read the full content of a stored large tool output artifact."
    parameters = {
        "type": "object",
        "properties": {"artifact_id": {"type": "string", "description": "Artifact id to read"}},
        "required": ["artifact_id"],
    }

    def __init__(self, store: ArtifactStore | None = None):
        self.store = store or ArtifactStore()

    def execute(self, artifact_id: str) -> str:
        return self.store.read(artifact_id)


class SearchArtifactTool(Tool):
    name = "search_artifact"
    description = "Search a stored artifact for a keyword."
    parameters = {
        "type": "object",
        "properties": {
            "artifact_id": {"type": "string", "description": "Artifact id to search"},
            "keyword": {"type": "string", "description": "Keyword to find"},
        },
        "required": ["artifact_id", "keyword"],
    }

    def __init__(self, store: ArtifactStore | None = None):
        self.store = store or ArtifactStore()

    def execute(self, artifact_id: str, keyword: str) -> str:
        return self.store.search(artifact_id, keyword)


class ListArtifactsTool(Tool):
    name = "list_artifacts"
    description = "List recently stored large tool output artifacts."
    parameters = {
        "type": "object",
        "properties": {},
        "required": [],
    }

    def __init__(self, store: ArtifactStore | None = None):
        self.store = store or ArtifactStore()

    def execute(self) -> str:
        artifacts = self.store.list()
        if not artifacts:
            return "No artifacts."
        return "\n".join(f"{a.artifact_id}\t{a.metadata}" for a in artifacts[:50])
