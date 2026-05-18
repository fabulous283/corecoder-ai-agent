"""File creation / overwrite."""

from pathlib import Path
from .base import Tool
from .edit import _changed_files
from ..safety.policy import WorkspacePolicy


class WriteFileTool(Tool):
    name = "write_file"
    mutates_files = True
    risk_level = "medium"
    description = (
        "Create a new file or completely overwrite an existing one. "
        "For small edits to existing files, prefer edit_file instead."
    )
    parameters = {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path for the file",
            },
            "content": {
                "type": "string",
                "description": "Full file content to write",
            },
        },
        "required": ["file_path", "content"],
    }

    def execute(self, file_path: str, content: str) -> str:
        try:
            policy = WorkspacePolicy()
            decision = policy.check_path(file_path, operation="write")
            if not decision.allowed:
                return f"Error: {decision.reason}"
            p = Path(file_path).expanduser()
            if not p.is_absolute():
                p = policy.root / p
            p = p.resolve()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
            _changed_files.add(str(p))
            n_lines = content.count("\n") + (1 if content and not content.endswith("\n") else 0)
            return f"Wrote {n_lines} lines to {file_path}"
        except Exception as e:
            return f"Error: {e}"
