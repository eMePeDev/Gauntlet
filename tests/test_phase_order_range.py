"""`phase-order` in range mode: each commit is judged by the state it was made with."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from conftest import init_git_repo

from gauntlet.gates import gate_phase_order
from gauntlet.state import ProjectState
from gauntlet.verdict import format_human, run_verdict


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


def _state(root: Path, approved: bool = True, **phases: str) -> None:
    path = root / "core/state.json"
    path.parent.mkdir(exist_ok=True)
    features = {
        fid: {"phase": phase, "artifacts": {"tasks": {"hash": "x", "approved": approved}}, "modules": []}
        for fid, phase in phases.items()
    }
    path.write_text(json.dumps({"charter": None, "features": features}), encoding="utf-8")


def _commit(root: Path, subject: str, source: str | None = None) -> None:
    if source is not None:
        (root / "app.py").write_text(source, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "--allow-empty", "-m", subject)


def _judge(root: Path, mode: str = "range"):
    return gate_phase_order(root, ProjectState.load(root), mode)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A project whose earlier feature is done and pushed."""
    root = tmp_path / "project"
    root.mkdir()
    init_git_repo(root)
    _git(tmp_path, "init", "-q", "--bare", "remote.git")
    _state(root, old="done")
    _commit(root, "chore: old feature done")
    _git(root, "remote", "add", "origin", str(tmp_path / "remote.git"))
    _git(root, "push", "-q", "-u", "origin", "HEAD")
    return root


def test_staged_source_with_every_feature_done_blocks(repo: Path) -> None:
    (repo / "app.py").write_text("1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    passed, message = _judge(repo, "staged")
    assert passed is False and "gauntlet specify" in message


def test_implement_without_approved_tasks_does_not_count(repo: Path) -> None:
    _state(repo, approved=False, new="implement")
    (repo / "app.py").write_text("1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    assert _judge(repo, "staged")[0] is False


def test_a_feature_finished_before_the_push_passes(repo: Path) -> None:
    _state(repo, old="done", new="implement")
    _commit(repo, "docs: start new")
    _commit(repo, "feat: one", "1\n")
    _commit(repo, "feat: two", "2\n")
    _state(repo, old="done", new="done")
    _commit(repo, "chore: new done")
    assert _judge(repo) == (True, "a feature was in the implement phase for each of 2 source commit(s)")


def test_source_after_done_blocks_and_names_only_that_commit(repo: Path) -> None:
    _state(repo, new="implement")
    _commit(repo, "feat: covered", "1\n")
    _state(repo, new="done")
    _commit(repo, "chore: new done")
    _commit(repo, "fix: sneaked in", "2\n")
    passed, message = _judge(repo)
    assert passed is False
    assert f"{_git(repo, 'rev-parse', '--short', 'HEAD').strip()} fix: sneaked in" in message
    assert "feat: covered" not in message
    assert "[BLOCK] (hard) phase-order" in format_human(run_verdict(repo, "prepush"))


def test_last_source_commit_together_with_done_passes(repo: Path) -> None:
    _state(repo, new="implement")
    _commit(repo, "docs: start new")
    _state(repo, new="done")
    _commit(repo, "feat: finish", "1\n")
    assert _judge(repo)[0] is True


def test_a_whole_feature_squashed_locally_passes_but_later_source_does_not(repo: Path) -> None:
    _state(repo, old="done", new="done")
    _commit(repo, "feat: new, squashed", "1\n")
    assert _judge(repo)[0] is True
    _commit(repo, "fix: later", "2\n")
    assert _judge(repo)[0] is False


def test_merge_commit_is_not_judged(repo: Path) -> None:
    branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip()
    _git(repo, "checkout", "-q", "-b", "side")
    _state(repo, old="done", new="implement")
    _commit(repo, "feat: side", "1\n")
    _state(repo, old="done", new="done")
    _commit(repo, "chore: done")
    _git(repo, "checkout", "-q", branch)
    (repo / "notes.md").write_text("n\n", encoding="utf-8")
    _commit(repo, "docs: notes")
    _git(repo, "merge", "-q", "--no-ff", "-m", "merge side", "side")
    assert _judge(repo) == (True, "a feature was in the implement phase for each of 1 source commit(s)")


def test_empty_range_passes(repo: Path) -> None:
    assert _judge(repo) == (True, "no source changes to check")


def test_commits_older_than_the_state_file_are_not_judged(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _commit(tmp_path, "feat: before gauntlet", "1\n")
    assert _judge(tmp_path)[0] is True


def test_deleting_the_state_file_does_not_open_the_gate(repo: Path) -> None:
    (repo / "core/state.json").unlink()
    _commit(repo, "feat: no state", "1\n")
    assert _judge(repo)[0] is False


def test_unreadable_state_covers_nothing(repo: Path) -> None:
    (repo / "core/state.json").write_text("{broken", encoding="utf-8")
    _commit(repo, "chore: break the state")
    _commit(repo, "feat: x", "1\n")
    passed, message = gate_phase_order(repo, ProjectState(root=repo), "range")
    assert passed is False and "feat: x" in message


def test_first_commit_of_a_repository_is_judged_by_its_own_state(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _state(tmp_path, new="implement")
    (tmp_path / "app.py").write_text("1\n", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "--amend", "-m", "feat: root")
    assert _judge(tmp_path)[0] is True
    _state(tmp_path, approved=False, new="tasks")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "--amend", "-m", "feat: root")
    assert _judge(tmp_path)[0] is False
