"""User-owned evolving skill lessons."""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from ..paths import corecoder_home


@dataclass
class SkillLesson:
    skill_name: str
    content: str
    source: str
    created_at: str
    run_id: str | None = None


class SkillLessonStore:
    def __init__(self, path: str | Path | None = None, lesson_limit: int | None = None):
        self.path = Path(path) if path is not None else corecoder_home() / "skills" / "lessons.jsonl"
        self.lesson_limit = lesson_limit or int(os.getenv("CORECODER_SKILL_LESSON_LIMIT", "20"))

    def add(self, skill_name: str, content: str, *, source: str, run_id: str | None = None) -> None:
        existing = self.get(skill_name)
        if any(item.content == content for item in existing):
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lesson = SkillLesson(
            skill_name=skill_name,
            content=content,
            source=source,
            created_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
            run_id=run_id,
        )
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(lesson), ensure_ascii=False) + "\n")
        self._trim(skill_name)

    def get(self, skill_name: str) -> list[SkillLesson]:
        if not self.path.exists():
            return []
        lessons = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                item = SkillLesson(**json.loads(line))
            except Exception:
                continue
            if item.skill_name == skill_name:
                lessons.append(item)
        return lessons

    def all(self) -> list[SkillLesson]:
        if not self.path.exists():
            return []
        lessons = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    lessons.append(SkillLesson(**json.loads(line)))
                except Exception:
                    continue
        return lessons

    def _trim(self, skill_name: str) -> None:
        if not self.path.exists():
            return
        all_lessons = self.all()
        skill_lessons = [item for item in all_lessons if item.skill_name == skill_name]
        if len(skill_lessons) <= self.lesson_limit:
            return
        keep_ids = {id(item) for item in skill_lessons[-self.lesson_limit:]}
        kept = [item for item in all_lessons if item.skill_name != skill_name or id(item) in keep_ids]
        with self.path.open("w", encoding="utf-8") as f:
            for item in kept:
                f.write(json.dumps(asdict(item), ensure_ascii=False) + "\n")
