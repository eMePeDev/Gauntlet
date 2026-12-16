from __future__ import annotations

import subprocess
from pathlib import Path

from conftest import init_git_repo, stage
from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.gates import gate_task_diff_sync
from gauntlet.state import ProjectState

runner = CliRunner()

TASKS_ALL_DONE = "# Tasks\n\n- [x] **A — first.**\n- [x] **B — second.**\n"
TASKS_ONE_OPEN = "# Tasks\n\n- [x] **A — first.**\n- [ ] **B — second.**\n"


def _feature_in_implement(root: Path, tasks: str) -> None:
    """A git repo with feature `shop` approved into implement, committed."""
    init_git_repo(root)
    docs = root / "specs/shop"

    def run(*args: str) -> None:
        result = runner.invoke(app, [*args, "--path", str(root)])
        assert result.exit_code == 0, result.output

    run("specify", "shop", "A shop")
    (docs / "spec.md").write_text("# Feature Specification: shop\n\nNo open questions.\n", encoding="utf-8")
    run("refine", "shop")
    run("refined", "shop")
    (docs / "plan.md").write_text("# Plan\n", encoding="utf-8")
    run("planned", "shop")
    (docs / "tasks.md").write_text(tasks, encoding="utf-8")
    run("approve", "shop")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "feature shop"], cwd=root, check=True)


def _state_bytes(root: Path) -> bytes:
    return (root / "core/state.json").read_bytes()


def test_done_refused_before_implement(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    runner.invoke(app, ["specify", "shop", "A shop", "--path", str(tmp_path)])
    before = _state_bytes(tmp_path)

    result = runner.invoke(app, ["done", "shop", "--path", str(tmp_path)])

    assert result.exit_code == 1
    assert "gauntlet approve shop" in result.output
    assert _state_bytes(tmp_path) == before


def test_done_refused_for_unknown_feature(tmp_path: Path) -> None:
    init_git_repo(tmp_path)

    result = runner.invoke(app, ["done", "ghost", "--path", str(tmp_path)])

    assert result.exit_code == 1
    assert "not specified" in result.output


def test_done_refused_with_an_unchecked_task(tmp_path: Path) -> None:
    _feature_in_implement(tmp_path, TASKS_ONE_OPEN)
    before = _state_bytes(tmp_path)

    result = runner.invoke(app, ["done", "shop", "--path", str(tmp_path)])

    assert result.exit_code == 1
    assert "1 task(s) still unchecked" in result.output
    assert "- [ ] **B — second.**" in result.output
    assert _state_bytes(tmp_path) == before


def test_done_refused_on_a_failing_verdict(tmp_path: Path) -> None:
    _feature_in_implement(tmp_path, TASKS_ALL_DONE)
    # Any spec with an open clarification marker blocks `clarifications-resolved`.
    other = tmp_path / "specs/other/spec.md"
    other.parent.mkdir(parents=True)
    other.write_text("[NEEDS CLARIFICATION: who pays?]\n", encoding="utf-8")
    before = _state_bytes(tmp_path)

    result = runner.invoke(app, ["done", "shop", "--path", str(tmp_path)])

    assert result.exit_code == 1
    assert "[BLOCK] (hard) clarifications-resolved" in result.output
    assert _state_bytes(tmp_path) == before


def test_done_succeeds_and_sets_the_phase(tmp_path: Path) -> None:
    _feature_in_implement(tmp_path, TASKS_ALL_DONE)
    assert not (tmp_path / "themis.toml").exists()  # no [github] table at all

    result = runner.invoke(app, ["done", "shop", "--path", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert "'shop' is done." in result.output
    assert ProjectState.load(tmp_path).features["shop"].phase == "done"


def test_done_feature_does_not_trip_task_diff_sync(tmp_path: Path) -> None:
    _feature_in_implement(tmp_path, "# Tasks\n\n- [ ] **A — never checked.**\n")
    state = ProjectState.load(tmp_path)
    state.features["shop"].phase = "done"
    state.save()
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")

    passed, _ = gate_task_diff_sync(tmp_path, ProjectState.load(tmp_path), "staged")

    assert passed
