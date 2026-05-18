"""Configuration - env vars and defaults."""

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv():
    """Load .env from cwd, walking up to home dir. No-op if python-dotenv missing."""
    try:
        from dotenv import load_dotenv
        # search cwd first, then parent dirs up to ~
        env_path = Path(".env")
        if not env_path.exists():
            cur = Path.cwd()
            home = Path.home()
            while cur != home and cur != cur.parent:
                candidate = cur / ".env"
                if candidate.exists():
                    env_path = candidate
                    break
                cur = cur.parent
        load_dotenv(env_path, override=False)
    except ImportError:
        pass  # python-dotenv not installed, silently skip


@dataclass
class Config:
    model: str = "gpt-4o"
    api_key: str = ""
    base_url: str | None = None
    max_tokens: int = 4096
    temperature: float = 0.0
    max_context_tokens: int = 128_000
    provider: str = "openai"
    context_counter: str = "auto"
    approval_policy: str = "strict"
    allow_outside_workspace: bool = False
    memory_enabled: bool = True
    trace_enabled: bool = True
    skills_enabled: bool = True
    skill_evolution_enabled: bool = True
    skill_lesson_limit: int = 20
    prompt_cache_enabled: bool = True
    project_cache_enabled: bool = True
    agent_roles_enabled: bool = True

    @classmethod
    def from_env(cls) -> "Config":
        # load .env if present (won't override existing env vars)
        _load_dotenv()
        # pick up common env vars automatically
        api_key = (
            os.getenv("CORECODER_API_KEY")
            or os.getenv("OPENAI_API_KEY")
            or os.getenv("DEEPSEEK_API_KEY")
            or ""
        )
        return cls(
            model=os.getenv("CORECODER_MODEL", "gpt-4o"),
            api_key=api_key,
            base_url=os.getenv("OPENAI_BASE_URL") or os.getenv("CORECODER_BASE_URL"),
            max_tokens=int(os.getenv("CORECODER_MAX_TOKENS", "4096")),
            temperature=float(os.getenv("CORECODER_TEMPERATURE", "0")),
            max_context_tokens=int(os.getenv("CORECODER_MAX_CONTEXT", "128000")),
            provider=os.getenv("CORECODER_PROVIDER", "openai"),
            context_counter=os.getenv("CORECODER_CONTEXT_COUNTER", "auto"),
            approval_policy=os.getenv("CORECODER_APPROVAL_POLICY", "strict"),
            allow_outside_workspace=os.getenv("CORECODER_ALLOW_OUTSIDE_WORKSPACE", "false").lower() == "true",
            memory_enabled=os.getenv("CORECODER_MEMORY_ENABLED", "true").lower() != "false",
            trace_enabled=os.getenv("CORECODER_TRACE_ENABLED", "true").lower() != "false",
            skills_enabled=os.getenv("CORECODER_SKILLS_ENABLED", "true").lower() != "false",
            skill_evolution_enabled=os.getenv("CORECODER_SKILL_EVOLUTION_ENABLED", "true").lower() != "false",
            skill_lesson_limit=int(os.getenv("CORECODER_SKILL_LESSON_LIMIT", "20")),
            prompt_cache_enabled=os.getenv("CORECODER_PROMPT_CACHE_ENABLED", "true").lower() != "false",
            project_cache_enabled=os.getenv("CORECODER_PROJECT_CACHE_ENABLED", "true").lower() != "false",
            agent_roles_enabled=os.getenv("CORECODER_AGENT_ROLES_ENABLED", "true").lower() != "false",
        )
