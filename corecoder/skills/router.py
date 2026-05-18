"""Keyword-based first version of skill routing."""

from __future__ import annotations

from dataclasses import dataclass

from .base import Skill


@dataclass
class SkillRouteResult:
    skill: Skill
    score: int
    matched_keywords: list[str]
    reason: str


class SkillRouter:
    KEYWORDS = {
        "bug_fix": [
            "bug",
            "error",
            "traceback",
            "failed",
            "报错",
            "修复",
            "失败",
            "鎶ラ敊",
            "淇",
            "澶辫触",
        ],
        "refactor": ["refactor", "重构", "clean", "整理", "閲嶆瀯", "鏁寸悊"],
        "test_runner": ["test", "pytest", "unittest", "测试", "娴嬭瘯"],
        "code_analysis": [
            "explain",
            "analyze",
            "分析",
            "讲解",
            "解释",
            "鍒嗘瀽",
            "璁茶В",
            "瑙ｉ噴",
        ],
        "project_summary": ["project", "structure", "架构", "总结", "项目", "鏋舵瀯", "鎬荤粨", "椤圭洰"],
    }

    def __init__(self, skills: list[Skill]):
        self.skills = {skill.name: skill for skill in skills}

    def route(self, user_input: str, limit: int = 2) -> list[Skill]:
        return [result.skill for result in self.route_explained(user_input, limit=limit)]

    def route_explained(self, user_input: str, limit: int = 2) -> list[SkillRouteResult]:
        text = user_input.lower()
        scored: list[SkillRouteResult] = []
        for name, keywords in self.KEYWORDS.items():
            matched = [kw for kw in keywords if kw.lower() in text]
            score = len(matched)
            if score and name in self.skills:
                scored.append(
                    SkillRouteResult(
                        skill=self.skills[name],
                        score=score,
                        matched_keywords=matched,
                        reason=f"matched keywords: {', '.join(matched)}",
                    )
                )
        scored.sort(key=lambda item: item.score, reverse=True)
        if not scored and "code_analysis" in self.skills:
            return [
                SkillRouteResult(
                    skill=self.skills["code_analysis"],
                    score=0,
                    matched_keywords=[],
                    reason="fallback default skill",
                )
            ]
        return scored[:limit]


def render_skills(skills: list[Skill]) -> str:
    if not skills:
        return ""
    parts = ["# Relevant Skills"]
    for skill in skills:
        parts.append(
            f"## {skill.name}\n"
            f"{skill.description}\n"
            f"When to use: {skill.when_to_use}\n"
            f"Allowed workflow: {skill.prompt}\n"
            f"Useful tools: {', '.join(skill.tools)}\n"
            f"Risk policy: {skill.risk_policy}\n"
            f"Lessons: {'; '.join(skill.lessons[:5]) if skill.lessons else '(none)'}"
        )
    return "\n\n".join(parts)
