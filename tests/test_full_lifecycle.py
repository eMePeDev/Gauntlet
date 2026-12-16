from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.state import ProjectState

runner = CliRunner()


def _clear_markers(path: Path) -> None:
    content = path.read_text(encoding="utf-8")
    lines = [line for line in content.splitlines() if "[NEEDS CLARIFICATION" not in line]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_full_lifecycle_specify_through_approve(tmp_path: Path) -> None:
    p = str(tmp_path)

    result = runner.invoke(app, ["specify", "checkout", "desc", "--path", p])
    assert result.exit_code == 0, result.output
    spec_path = tmp_path / "specs" / "checkout" / "spec.md"
    assert spec_path.exists()

    _clear_markers(spec_path)

    result = runner.invoke(app, ["refined", "checkout", "--path", p])
    assert result.exit_code == 0, result.output
    plan_path = tmp_path / "specs" / "checkout" / "plan.md"
    assert plan_path.exists()

    result = runner.invoke(app, ["planned", "checkout", "--path", p])
    assert result.exit_code == 0, result.output
    tasks_path = tmp_path / "specs" / "checkout" / "tasks.md"
    assert tasks_path.exists()

    result = runner.invoke(app, ["approve", "checkout", "--path", p])
    assert result.exit_code == 0, result.output

    state = ProjectState.load(tmp_path)
    assert state.features["checkout"].phase == "implement"
    assert state.is_approved("checkout", "tasks") is True


def test_implement_refused_before_tasks_approved(tmp_path: Path) -> None:
    p = str(tmp_path)
    runner.invoke(app, ["specify", "checkout", "desc", "--path", p])

    result = runner.invoke(app, ["implement", "checkout", "--path", p])

    assert result.exit_code == 1
    assert "gauntlet approve checkout" in result.output


def test_tasks_blocked_before_planned_approved(tmp_path: Path) -> None:
    p = str(tmp_path)
    runner.invoke(app, ["specify", "checkout", "desc", "--path", p])

    result = runner.invoke(app, ["tasks", "checkout", "--path", p])

    assert result.exit_code == 1
    assert "gauntlet planned checkout" in result.output


def test_approve_refused_without_tasks_recorded(tmp_path: Path) -> None:
    p = str(tmp_path)
    runner.invoke(app, ["specify", "checkout", "desc", "--path", p])

    result = runner.invoke(app, ["approve", "checkout", "--path", p])

    assert result.exit_code == 1
    assert "gauntlet tasks checkout" in result.output
