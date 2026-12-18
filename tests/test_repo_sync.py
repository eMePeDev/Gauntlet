from __future__ import annotations

import subprocess
from pathlib import Path

from conftest import init_git_repo
from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.phases import check_repo_up_to_date
from gauntlet.state import ProjectState

runner = CliRunner()


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def _configure(repo: Path) -> None:
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")


def _commit(repo: Path, name: str) -> None:
    (repo / name).write_text(f"{name}\n", encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", f"add {name}")


def _clones(tmp_path: Path) -> tuple[Path, Path, Path]:
    """A bare remote, the project clone and a teammate's clone, both up to date."""
    remote, project, teammate = tmp_path / "remote.git", tmp_path / "project", tmp_path / "teammate"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    _git(tmp_path, "clone", "-q", str(remote), str(project))
    _configure(project)
    _git(project, "checkout", "-q", "-b", "main")
    _commit(project, "README.md")
    _git(project, "push", "-q", "-u", "origin", "main")
    _git(tmp_path, "clone", "-q", str(remote), str(teammate))
    _configure(teammate)
    return remote, project, teammate


def _ready_for_refined(project: Path) -> None:
    runner.invoke(app, ["specify", "checkout", "desc", "--path", str(project)])
    (project / "specs" / "checkout" / "spec.md").write_text("# Spec\n\nAll clear.\n", encoding="utf-8")


# --- check_repo_up_to_date ---------------------------------------------------


def test_equal_is_ok(tmp_path: Path) -> None:
    _, project, _ = _clones(tmp_path)
    sync = check_repo_up_to_date(project)
    assert (sync.status, sync.upstream, sync.behind) == ("ok", "origin/main", 0)


def test_ahead_is_ok(tmp_path: Path) -> None:
    _, project, _ = _clones(tmp_path)
    _commit(project, "local.txt")
    assert check_repo_up_to_date(project).status == "ok"


def test_behind_after_fetch(tmp_path: Path) -> None:
    _, project, teammate = _clones(tmp_path)
    _commit(teammate, "one.txt")
    _commit(teammate, "two.txt")
    _git(teammate, "push", "-q", "origin", "main")

    sync = check_repo_up_to_date(project)

    assert (sync.status, sync.branch, sync.upstream, sync.behind) == ("behind", "main", "origin/main", 2)


def test_not_a_git_repository_is_skipped(tmp_path: Path) -> None:
    sync = check_repo_up_to_date(tmp_path)
    assert (sync.status, sync.reason) == ("skipped", "not a git repository")


def test_no_upstream_is_skipped(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    sync = check_repo_up_to_date(tmp_path)
    assert sync.status == "skipped"
    assert sync.reason.endswith("has no upstream")


def test_unreachable_remote_is_skipped(tmp_path: Path) -> None:
    remote, project, _ = _clones(tmp_path)
    remote.rename(tmp_path / "gone.git")

    sync = check_repo_up_to_date(project)

    assert (sync.status, sync.reason) == ("skipped", "could not fetch origin/main")


# --- the four commands -------------------------------------------------------


def test_refined_refuses_when_behind_and_writes_nothing(tmp_path: Path) -> None:
    _, project, teammate = _clones(tmp_path)
    _ready_for_refined(project)
    _commit(teammate, "one.txt")
    _git(teammate, "push", "-q", "origin", "main")

    result = runner.invoke(app, ["refined", "checkout", "--path", str(project)])

    assert result.exit_code == 1
    assert "main is 1 commit(s) behind origin/main: update it first" in result.output
    assert not (project / "specs" / "checkout" / "plan.md").exists()
    assert ProjectState.load(project).is_approved("checkout", "refined") is False


def test_skip_flag_continues_when_behind(tmp_path: Path) -> None:
    _, project, teammate = _clones(tmp_path)
    _ready_for_refined(project)
    _commit(teammate, "one.txt")
    _git(teammate, "push", "-q", "origin", "main")

    result = runner.invoke(app, ["refined", "checkout", "--skip-sync-check", "--path", str(project)])

    assert result.exit_code == 0, result.output
    assert "repository up-to-date check skipped (--skip-sync-check)" in result.output
    assert (project / "specs" / "checkout" / "plan.md").exists()


def test_up_to_date_continues_silently(tmp_path: Path) -> None:
    _, project, _ = _clones(tmp_path)
    _ready_for_refined(project)

    result = runner.invoke(app, ["refined", "checkout", "--path", str(project)])

    assert result.exit_code == 0, result.output
    assert "up-to-date check" not in result.output


def test_no_upstream_warns_and_continues(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _ready_for_refined(tmp_path)

    result = runner.invoke(app, ["refined", "checkout", "--path", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert "warning: repository up-to-date check skipped: branch" in result.output


def test_plan_approve_and_implement_also_check(tmp_path: Path) -> None:
    _, project, teammate = _clones(tmp_path)
    _ready_for_refined(project)
    runner.invoke(app, ["refined", "checkout", "--path", str(project)])
    runner.invoke(app, ["planned", "checkout", "--path", str(project)])
    _commit(teammate, "one.txt")
    _git(teammate, "push", "-q", "origin", "main")

    for command in ("plan", "approve", "implement"):
        result = runner.invoke(app, [command, "checkout", "--path", str(project)])
        assert result.exit_code == 1, command
        assert "behind origin/main" in result.output, command
    assert ProjectState.load(project).features["checkout"].phase != "implement"
