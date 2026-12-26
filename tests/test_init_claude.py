from __future__ import annotations

import json
import re
from pathlib import Path

from gauntlet.scaffolding import (
    CLAUDE_SETTINGS,
    CREATED,
    REFRESHED,
    RTK_SESSION_COMMAND,
    UNCHANGED,
    apply_scaffold,
    iter_scaffold,
)

COMMANDS = {f"gauntlet-{phase}.md" for phase in ("specify", "refine", "plan", "tasks", "implement")}
SKILLS = {"spec-cost-tracking/SKILL.md", "harness-bootstrap/SKILL.md", "task-loop/SKILL.md", "verdict-triage/SKILL.md", "add-guardrail/SKILL.md", "public-push-check/SKILL.md", "architecture-review/SKILL.md", "estimate/SKILL.md", "toth/SKILL.md", "toth/templates/flow.md", "toth/templates/module.md"}
REMOVED = re.compile(r"check-greenfield|add-guardrail|add-skill|atlas|Sanctum|gauntlet themis")


def _statuses(report) -> dict[str, str]:
    return {path: status for status, path in report.entries}


def _rtk_hooks(root: Path) -> list[dict]:
    settings = json.loads((root / CLAUDE_SETTINGS).read_text(encoding="utf-8"))
    return [
        hook
        for entry in settings["hooks"]["SessionStart"]
        for hook in entry["hooks"]
        if hook.get("command") == RTK_SESSION_COMMAND
    ]


def test_init_creates_exactly_the_claude_files(tmp_path: Path) -> None:
    report = apply_scaffold(tmp_path, "demo")

    commands = {p.name for p in (tmp_path / ".claude/commands").iterdir()}
    skills = {
        p.relative_to(tmp_path / ".claude/skills").as_posix()
        for p in (tmp_path / ".claude/skills").rglob("*")
        if p.is_file()
    }
    assert commands == COMMANDS
    assert skills == SKILLS
    assert _statuses(report)[CLAUDE_SETTINGS] == CREATED
    assert len(_rtk_hooks(tmp_path)) == 1


def test_wrappers_name_only_real_subcommands() -> None:
    wrappers = [f for f in iter_scaffold() if f.target.parts[:2] == (".claude", "commands")]
    assert {f.target.name for f in wrappers} == COMMANDS
    for wrapper in wrappers:
        text = wrapper.content.decode("utf-8")
        assert not REMOVED.search(text), wrapper.target
        assert text.startswith("---\ndescription: ")


def test_second_run_leaves_settings_unchanged(tmp_path: Path) -> None:
    apply_scaffold(tmp_path, "demo")
    before = (tmp_path / CLAUDE_SETTINGS).read_bytes()

    report = apply_scaffold(tmp_path, "demo")

    assert _statuses(report)[CLAUDE_SETTINGS] == UNCHANGED
    assert (tmp_path / CLAUDE_SETTINGS).read_bytes() == before


def test_existing_settings_are_preserved_and_extended(tmp_path: Path) -> None:
    settings = tmp_path / CLAUDE_SETTINGS
    settings.parent.mkdir(parents=True)
    settings.write_text(
        json.dumps(
            {
                "permissions": {"allow": ["Bash(npm test)"]},
                "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo hi"}]}]},
            }
        ),
        encoding="utf-8",
    )

    report = apply_scaffold(tmp_path, "demo")

    data = json.loads(settings.read_text(encoding="utf-8"))
    assert _statuses(report)[CLAUDE_SETTINGS] == REFRESHED
    assert data["permissions"] == {"allow": ["Bash(npm test)"]}
    commands = [h["command"] for e in data["hooks"]["SessionStart"] for h in e["hooks"]]
    assert commands == ["echo hi", RTK_SESSION_COMMAND]
    assert not settings.with_suffix(".json.tmp").exists()


def test_unparseable_settings_left_byte_identical_with_warning(tmp_path: Path) -> None:
    settings = tmp_path / CLAUDE_SETTINGS
    settings.parent.mkdir(parents=True)
    broken = b'{"hooks": {,,}\n'
    settings.write_bytes(broken)

    report = apply_scaffold(tmp_path, "demo")

    assert report.ok
    assert settings.read_bytes() == broken
    assert CLAUDE_SETTINGS not in _statuses(report)
    assert any(CLAUDE_SETTINGS in warning for warning in report.warnings)


def test_settings_with_unexpected_shape_left_untouched(tmp_path: Path) -> None:
    settings = tmp_path / CLAUDE_SETTINGS
    settings.parent.mkdir(parents=True)
    for content in ("[]\n", '{"hooks": []}\n', '{"hooks": {"SessionStart": [42]}}\n'):
        settings.write_text(content, encoding="utf-8")

        report = apply_scaffold(tmp_path, "demo")

        assert report.ok
        assert settings.read_text(encoding="utf-8") == content
        assert any(CLAUDE_SETTINGS in warning for warning in report.warnings)
