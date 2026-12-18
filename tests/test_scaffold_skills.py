"""Shape rules for every skill the scaffold ships (agent-skills FR2, FR3, FR9)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

SKILLS_DIR = Path(__file__).resolve().parents[1] / "src/gauntlet/scaffold/managed/dot-claude/skills"
SKILL_FILES = sorted(SKILLS_DIR.glob("*/SKILL.md"))
# Skills added by agent-skills and architecture-rules; they must be invocable by name.
USER_INVOCABLE = {"task-loop", "verdict-triage", "add-guardrail", "public-push-check", "architecture-review"}
GUARDRAIL_ID = re.compile(r"GR-[a-z0-9]")


def front_matter(text: str) -> dict:
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    assert match, "SKILL.md must open with a --- front matter block"
    data = yaml.safe_load(match.group(1))
    assert isinstance(data, dict), "front matter must be a mapping"
    return data


def guardrail_ids(text: str) -> list[str]:
    return [m.group(0) for m in GUARDRAIL_ID.finditer(text)]


def test_every_expected_skill_is_shipped() -> None:
    assert USER_INVOCABLE <= {p.parent.name for p in SKILL_FILES}


@pytest.mark.parametrize("skill", SKILL_FILES, ids=lambda p: p.parent.name)
def test_front_matter(skill: Path) -> None:
    data = front_matter(skill.read_text(encoding="utf-8"))
    assert data.get("name") == skill.parent.name
    assert isinstance(data.get("description"), str) and data["description"].strip()
    if skill.parent.name in USER_INVOCABLE:
        assert data.get("user-invocable") is True


@pytest.mark.parametrize("skill", SKILL_FILES, ids=lambda p: p.parent.name)
def test_guardrails_by_tag_never_by_id(skill: Path) -> None:
    assert guardrail_ids(skill.read_text(encoding="utf-8")) == []


def test_id_check_catches_a_planted_id() -> None:
    planted = "---\nname: x\ndescription: y\n---\nFollow GR-session-handoff here.\n"
    assert guardrail_ids(planted) == ["GR-s"]


def test_verdict_triage_covers_every_gate_and_evaluated_kind() -> None:
    from gauntlet.gates import _RULE_EVALUATORS
    from gauntlet.verdict import _BUILTIN_GATES

    text = (SKILLS_DIR / "verdict-triage/SKILL.md").read_text(encoding="utf-8")
    for name in [*_BUILTIN_GATES, *_RULE_EVALUATORS]:
        assert f"`{name}`" in text, name


def test_add_guardrail_lists_every_evaluated_kind() -> None:
    from gauntlet.gates import _RULE_EVALUATORS

    text = (SKILLS_DIR / "add-guardrail/SKILL.md").read_text(encoding="utf-8")
    for kind in _RULE_EVALUATORS:
        assert f"`{kind}`" in text, kind
