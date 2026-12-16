from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.state import ProjectState

runner = CliRunner()


def test_refined_approves_and_writes_plan(tmp_path: Path) -> None:
    runner.invoke(app, ["specify", "checkout", "desc", "--path", str(tmp_path)])
    (tmp_path / "specs" / "checkout" / "spec.md").write_text(
        "# Feature Specification: checkout\n\nAll clear.\n", encoding="utf-8"
    )

    result = runner.invoke(app, ["refined", "checkout", "--path", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "specs" / "checkout" / "plan.md").exists()
    state = ProjectState.load(tmp_path)
    assert state.is_approved("checkout", "refined") is True


def test_plan_blocked_before_refined_approved(tmp_path: Path) -> None:
    runner.invoke(app, ["specify", "checkout", "desc", "--path", str(tmp_path)])

    result = runner.invoke(app, ["plan", "checkout", "--path", str(tmp_path)])

    assert result.exit_code == 1
    assert "gauntlet refined checkout" in result.output


def test_planned_approves_and_writes_tasks(tmp_path: Path) -> None:
    runner.invoke(app, ["specify", "checkout", "desc", "--path", str(tmp_path)])
    (tmp_path / "specs" / "checkout" / "spec.md").write_text(
        "# Feature Specification: checkout\n\nAll clear.\n", encoding="utf-8"
    )
    runner.invoke(app, ["refined", "checkout", "--path", str(tmp_path)])

    result = runner.invoke(app, ["planned", "checkout", "--path", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "specs" / "checkout" / "tasks.md").exists()
    state = ProjectState.load(tmp_path)
    assert state.is_approved("checkout", "planned") is True
