"""Workspace and command safety policies."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class PolicyDecision:
    allowed: bool
    reason: str
    risk_level: str = "low"
    category: str = "read_only"
    requires_approval: bool = False


class WorkspacePolicy:
    """Conservative default filesystem policy."""

    SENSITIVE_NAMES = {
        ".env",
        ".env.local",
        ".env.production",
        "id_rsa",
        "id_dsa",
        "id_ed25519",
        "known_hosts",
    }
    SENSITIVE_PATTERNS = (
        "secret",
        "token",
        "credential",
        "apikey",
        "api_key",
        "password",
        "private_key",
    )

    def __init__(self, root: str | Path | None = None, allow_outside: bool | None = None):
        self.root = Path(root or os.getcwd()).expanduser().resolve()
        if allow_outside is None:
            allow_outside = os.getenv("CORECODER_ALLOW_OUTSIDE_WORKSPACE", "false").lower() == "true"
        self.allow_outside = allow_outside

    def check_path(self, path: str | Path, *, operation: str) -> PolicyDecision:
        raw = Path(path).expanduser()
        candidate = raw if raw.is_absolute() else self.root / raw
        try:
            resolved = candidate.resolve(strict=False)
        except OSError as e:
            return PolicyDecision(False, f"path resolution failed: {e}", "medium")

        if self._is_sensitive(resolved):
            return PolicyDecision(False, f"sensitive path denied: {resolved}", "critical")

        if not self.allow_outside and not self._within_root(resolved):
            return PolicyDecision(False, f"path outside workspace denied: {resolved}", "high")

        if candidate.exists() and candidate.is_symlink():
            try:
                target = candidate.resolve(strict=True)
            except OSError:
                return PolicyDecision(False, f"broken symlink denied: {candidate}", "medium")
            if not self.allow_outside and not self._within_root(target):
                return PolicyDecision(False, f"symlink escape denied: {candidate}", "critical")

        return PolicyDecision(True, "allowed", "medium" if operation == "write" else "low")

    def _within_root(self, path: Path) -> bool:
        try:
            path.relative_to(self.root)
            return True
        except ValueError:
            return False

    def _is_sensitive(self, path: Path) -> bool:
        parts = {p.lower() for p in path.parts}
        if ".git" in parts:
            return True
        name = path.name.lower()
        if name in self.SENSITIVE_NAMES:
            return True
        return any(pattern in name for pattern in self.SENSITIVE_PATTERNS)

    def describe(self) -> str:
        return (
            f"Workspace root: {self.root}\n"
            f"Allow outside workspace: {self.allow_outside}\n"
            "Sensitive files: .env, .git, private keys, token/secret/password files"
        )


class CommandPolicy:
    """Classify shell commands and decide whether they may run."""

    DESTRUCTIVE_PATTERNS = [
        (r"\brm\s+(-\w*)?-r\w*\s+(/|~|\$HOME|\.)?", "recursive delete"),
        (r"\brm\s+(-\w*)?-rf\s", "force recursive delete"),
        (r"\bsudo\b", "sudo command"),
        (r"\bmkfs\b", "format filesystem"),
        (r"\bdd\s+.*of=/dev/", "raw disk write"),
        (r">\s*/dev/sd[a-z]", "overwrite block device"),
        (r"\bchmod\s+(-R\s+)?777\s+/", "chmod 777 on root"),
        (r":\(\)\s*\{.*:\|:.*\}", "fork bomb"),
        (r"\bcurl\b.*\|\s*(sudo\s+)?(bash|sh)", "pipe curl to shell"),
        (r"\bwget\b.*\|\s*(sudo\s+)?(bash|sh)", "pipe wget to shell"),
        (r"\bgit\s+reset\s+--hard\b", "hard git reset"),
    ]
    NETWORK_PATTERNS = [r"\bcurl\b", r"\bwget\b", r"\bssh\b", r"\bscp\b"]
    INSTALL_PATTERNS = [r"\bpip\s+install\b", r"\bnpm\s+install\b", r"\buv\s+pip\s+install\b"]
    WRITE_PATTERNS = [r">\s*[\w./\\-]+", r"\bmkdir\b", r"\bmv\b", r"\bcp\b", r"\btouch\b"]
    SHELL_CONTROL_PATTERNS = [r"\|", r"&&", r"\|\|", r"`", r"\$\(", r"<"]

    def __init__(self, approval_policy: str | None = None):
        self.approval_policy = approval_policy or os.getenv("CORECODER_APPROVAL_POLICY", "strict")

    def evaluate(self, command: str) -> PolicyDecision:
        for pattern, reason in self.DESTRUCTIVE_PATTERNS:
            if re.search(pattern, command, re.IGNORECASE):
                return PolicyDecision(False, reason, "critical", "destructive")

        category = "read_only"
        risk = "low"
        if any(re.search(p, command, re.IGNORECASE) for p in self.INSTALL_PATTERNS):
            category, risk = "install", "high"
        elif any(re.search(p, command, re.IGNORECASE) for p in self.NETWORK_PATTERNS):
            category, risk = "network", "medium"
        elif any(re.search(p, command, re.IGNORECASE) for p in self.SHELL_CONTROL_PATTERNS):
            category, risk = "shell", "medium"
        elif any(re.search(p, command, re.IGNORECASE) for p in self.WRITE_PATTERNS):
            category, risk = "write", "medium"

        if category == "read_only":
            return PolicyDecision(True, "allowed", risk, category)
        if self.approval_policy == "unsafe":
            return PolicyDecision(True, f"allowed by {self.approval_policy}", risk, category)
        if self.approval_policy == "balanced" and category == "write":
            return PolicyDecision(True, "allowed by balanced policy", risk, category)
        return PolicyDecision(
            False,
            f"{category} command requires approval by {self.approval_policy} policy",
            risk,
            category,
            requires_approval=True,
        )
