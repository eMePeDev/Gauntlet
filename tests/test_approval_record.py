"""Who approved a document and how, and approvals that need a terminal."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from conftest import init_git_repo
from typer.testing import CliRunner

from gauntlet import cli
from gauntlet.config import GauntletConfig

runner = CliRunner()


def _run(root: Path, *args: str, answer: str | None = None):
    return runner.invoke(cli.app, [*args, "--path", str(root)], input=answer)


def _entry(root: Path, phase: str) -> dict:
    return json.loads((root / "core/state.json").read_text(encoding="utf-8"))["features"]["shop"]["artifacts"][phase]


def _terminal(monkeypatch, value: bool) -> None:
    monkeypatch.setattr(cli, "_in_terminal", lambda: value)


@pytest.fixture
def specified(tmp_path: Path) -> Path:
    init_git_repo(tmp_path)
    assert _run(tmp_path, "specify", "shop", "A shop").exit_code == 0
    (tmp_path / "specs/shop/spec.md").write_text("# Spec\n", encoding="utf-8")
    return tmp_path


def _write(root: Path, name: str) -> None:
    (root / "specs/shop" / name).write_text("- [ ] A\n", encoding="utf-8")


@pytest.mark.parametrize(("terminal", "via"), [(True, "terminal"), (False, "non-interactive")])
def test_every_approval_records_who_and_how(specified: Path, monkeypatch, terminal: bool, via: str) -> None:
    _terminal(monkeypatch, terminal)
    for command, phase, following in [
        ("refined", "refined", "plan.md"),
        ("planned", "planned", "tasks.md"),
        ("approve", "tasks", None),
    ]:
        assert _run(specified, command, "shop").exit_code == 0
        entry = _entry(specified, phase)
        assert (entry["approved_by"], entry["approved_via"]) == ("Test", via)
        if following:
            _write(specified, following)
    assert "test@example.com" not in (specified / "core/state.json").read_text(encoding="utf-8")


def test_reapprove_records_the_new_approver(specified: Path, monkeypatch) -> None:
    _run(specified, "refined", "shop")
    subprocess.run(["git", "config", "user.name", "Someone Else"], cwd=specified, check=True)
    _terminal(monkeypatch, True)
    assert _run(specified, "reapprove", "shop", "spec").exit_code == 0
    entry = _entry(specified, "refined")
    assert (entry["approved_by"], entry["approved_via"]) == ("Someone Else", "terminal")


def test_no_git_name_leaves_the_field_out(specified: Path, monkeypatch, tmp_path_factory) -> None:
    subprocess.run(["git", "config", "--unset", "user.name"], cwd=specified, check=True)
    empty = tmp_path_factory.mktemp("git") / "none"
    empty.write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(empty))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(empty))
    assert _run(specified, "refined", "shop").exit_code == 0
    assert "approved_by" not in _entry(specified, "refined")


@pytest.mark.parametrize("args", [("refined",), ("planned",), ("approve",), ("reapprove", "spec")])
@pytest.mark.parametrize(("terminal", "answer", "reason"), [(False, None, "interactive terminal"), (True, "n\n", "Not approved")])
def test_required_terminal_stops_before_any_write(
    specified: Path, monkeypatch, args: tuple, terminal: bool, answer: str | None, reason: str
) -> None:
    for command, following in (("refined", "plan.md"), ("planned", "tasks.md")):
        assert _run(specified, command, "shop").exit_code == 0
        _write(specified, following)
    GauntletConfig(approvals_require_terminal=True).save(specified)
    _terminal(monkeypatch, terminal)
    before = {p: p.read_bytes() for p in [specified / "core/state.json", *(specified / "specs/shop").iterdir()]}

    result = _run(specified, args[0], "shop", *args[1:], answer=answer)

    assert result.exit_code == 1
    assert reason in result.output
    assert {p: p.read_bytes() for p in before} == before


def test_required_terminal_accepts_a_yes(specified: Path, monkeypatch) -> None:
    GauntletConfig(approvals_require_terminal=True).save(specified)
    _terminal(monkeypatch, True)
    result = _run(specified, "refined", "shop", answer="y\n")
    assert result.exit_code == 0, result.output
    assert "Approve the spec of 'shop'?" in result.output
    assert _entry(specified, "refined")["approved_via"] == "terminal"


def test_the_setting_round_trips_and_is_off_by_default(tmp_path: Path) -> None:
    GauntletConfig(approvals_require_terminal=True).save(tmp_path)
    assert GauntletConfig.load(tmp_path).approvals_require_terminal is True
    GauntletConfig().save(tmp_path)
    assert "[approvals]" not in (tmp_path / "themis.toml").read_text(encoding="utf-8")
    assert GauntletConfig.load(tmp_path).approvals_require_terminal is False
