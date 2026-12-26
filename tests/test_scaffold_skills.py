"""Shape rules for every skill the scaffold ships (agent-skills FR2, FR3, FR9)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

SKILLS_DIR = Path(__file__).resolve().parents[1] / "src/gauntlet/scaffold/managed/dot-claude/skills"
SKILL_FILES = sorted(SKILLS_DIR.glob("*/SKILL.md"))
# Skills added by agent-skills and architecture-rules; they must be invocable by name.
USER_INVOCABLE = {"task-loop", "verdict-triage", "add-guardrail", "public-push-check", "architecture-review", "toth", "estimate"}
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


TOTH_TEMPLATES = SKILLS_DIR / "toth/templates"


@pytest.mark.parametrize("name", ["flow.md", "module.md"])
def test_toth_templates_hold_no_clarification_marker(name: str) -> None:
    assert "NEEDS CLARIFICATION" not in (TOTH_TEMPLATES / name).read_text(encoding="utf-8")


def test_filled_flow_template_passes_reference_checks(tmp_path: Path) -> None:
    from gauntlet import toth

    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "sync.py").write_text("def push():\n    pass\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_sync.py").write_text("", encoding="utf-8")
    text = (TOTH_TEMPLATES / "flow.md").read_text(encoding="utf-8")
    filled = (
        text.replace("<module>", "app")
        .replace("<flow>", "sync")
        .replace("<glob of a file whose change can change this flow>", "src/*.py")
        .replace("<commit sha this map was checked against>", "abc123")
        .replace("<path of a test that exercises this flow>", "tests/test_sync.py")
        .replace("<path/to/file.ext>::<symbol>", "src/sync.py::push")
    )
    doc = tmp_path / "toth" / "app" / "sync.md"
    doc.parent.mkdir(parents=True)
    doc.write_text(filled, encoding="utf-8")

    flows = toth.load_flows(tmp_path)

    assert [f.error for f in flows] == [None]
    assert toth.reference_problems(tmp_path, flows[0]) == []
    assert "src/sync.py::push" in filled


def test_unfilled_flow_template_has_no_false_references(tmp_path: Path) -> None:
    from gauntlet import toth

    text = (TOTH_TEMPLATES / "flow.md").read_text(encoding="utf-8")
    assert toth._REFERENCE.findall(text) == []


def test_the_estimate_skill_example_is_accepted_by_the_engine() -> None:
    import textwrap

    from gauntlet import estimates

    text = (SKILLS_DIR / "estimate/SKILL.md").read_text(encoding="utf-8")
    example = textwrap.dedent(re.search(r"( *)```markdown\n(.*?)\n *```", text, re.DOTALL).group(2))

    assert estimates.problems(estimates.parse(example)) == []


@pytest.mark.parametrize("command", ["gauntlet-specify", "gauntlet-tasks"])
def test_the_phase_wrappers_point_to_the_estimate_skill(command: str) -> None:
    text = (SKILLS_DIR.parent / "commands" / f"{command}.md").read_text(encoding="utf-8")
    assert "`estimate` skill" in text
