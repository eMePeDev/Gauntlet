from __future__ import annotations

from pathlib import Path

import pytest
from fake_gh import FakeGitHub, repo_of
from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.config import GauntletConfig
from gauntlet.github import IssueRef
from gauntlet.state import FeatureState, ProjectState

runner = CliRunner()


@pytest.fixture
def gh(tmp_path: Path, monkeypatch) -> FakeGitHub:
    return FakeGitHub(tmp_path / "gh").install(monkeypatch)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    return root


def _config(root: Path, issues: bool = True, repo: str | None = "acme/shop") -> None:
    GauntletConfig(github_issues=issues, github_repo=repo).save(root)


def _feature(root: Path, fid: str, phase: str, issue: IssueRef | None = None) -> None:
    state = ProjectState.load(root)
    state.features[fid] = FeatureState(fid, phase=phase, issue=issue)
    state.save()


def _cli(root: Path, *args: str):
    return runner.invoke(app, [*args, "--path", str(root)])


# --- link -------------------------------------------------------------------


@pytest.mark.parametrize("ref", ["acme/shop#4", "#4", "4"])
def test_link_accepts_full_and_short_refs(gh: FakeGitHub, project: Path, ref: str) -> None:
    _config(project)
    _feature(project, "checkout", "specify")
    gh.add_issue("acme/shop", 4)

    result = _cli(project, "link", "checkout", ref)

    assert result.exit_code == 0, result.output
    assert ProjectState.load(project).features["checkout"].issue == IssueRef("acme/shop", 4)
    assert gh.issue("acme/shop", 4)["labels"] == ["phase:specify"]


def test_link_refuses_unknown_feature(gh: FakeGitHub, project: Path) -> None:
    _config(project)
    gh.add_issue("acme/shop", 4)

    result = _cli(project, "link", "ghost", "acme/shop#4")

    assert result.exit_code == 1
    assert "gauntlet specify ghost" in result.output
    assert gh.calls() == []


def test_link_refuses_unreadable_issue(gh: FakeGitHub, project: Path) -> None:
    _config(project)
    _feature(project, "checkout", "specify")

    result = _cli(project, "link", "checkout", "acme/shop#99")

    assert result.exit_code == 1
    assert "Cannot read acme/shop#99" in result.output
    assert ProjectState.load(project).features["checkout"].issue is None


def test_link_refuses_issue_linked_to_another_feature(gh: FakeGitHub, project: Path) -> None:
    _config(project)
    _feature(project, "checkout", "specify", IssueRef("acme/shop", 4))
    _feature(project, "payments", "specify")
    gh.add_issue("acme/shop", 4)

    result = _cli(project, "link", "payments", "acme/shop#4")

    assert result.exit_code == 1
    assert "already linked to feature 'checkout'" in result.output
    assert ProjectState.load(project).features["payments"].issue is None


def test_link_with_opt_in_off_records_and_only_reads(gh: FakeGitHub, project: Path) -> None:
    _config(project, issues=False)
    _feature(project, "checkout", "specify")
    gh.add_issue("acme/shop", 4)

    result = _cli(project, "link", "checkout", "acme/shop#4")

    assert result.exit_code == 0, result.output
    assert "nothing was written" in result.output
    assert ProjectState.load(project).features["checkout"].issue == IssueRef("acme/shop", 4)
    assert gh.calls() and gh.write_calls() == []


def test_short_ref_with_malformed_default_names_the_key(gh: FakeGitHub, project: Path) -> None:
    _config(project, repo="acme")
    _feature(project, "checkout", "specify")

    result = _cli(project, "link", "checkout", "#4")

    assert result.exit_code == 1
    assert "[github] repo" in result.output
    assert gh.calls() == []


# --- sync -------------------------------------------------------------------


def test_sync_exits_1_with_opt_in_off(gh: FakeGitHub, project: Path) -> None:
    _config(project, issues=False)
    _feature(project, "checkout", "specify", IssueRef("acme/shop", 4))

    result = _cli(project, "sync")

    assert result.exit_code == 1
    assert "[github] issues is off" in result.output
    assert gh.calls() == []


def test_sync_refuses_unlinked_feature(gh: FakeGitHub, project: Path) -> None:
    _config(project)
    _feature(project, "checkout", "specify")

    result = _cli(project, "sync", "checkout")

    assert result.exit_code == 1
    assert "gauntlet link checkout" in result.output


def test_two_features_each_touch_only_their_own_repo(gh: FakeGitHub, project: Path) -> None:
    _config(project, repo=None)
    _feature(project, "checkout", "planned", IssueRef("acme/shop", 4))
    _feature(project, "blog", "tasks", IssueRef("acme/blog", 4))
    gh.add_issue("acme/shop", 4)
    gh.add_issue("acme/blog", 4)

    result = _cli(project, "sync")

    assert result.exit_code == 0, result.output
    assert gh.issue("acme/shop", 4)["labels"] == ["phase:planned"]
    assert gh.issue("acme/blog", 4)["labels"] == ["phase:tasks"]
    repos_by_call = [repo_of(call) for call in gh.calls()]
    assert None not in repos_by_call  # every call named its target
    assert set(repos_by_call) == {"acme/shop", "acme/blog"}


def test_label_swap_is_exclusive_and_keeps_other_labels(gh: FakeGitHub, project: Path) -> None:
    _config(project)
    _feature(project, "checkout", "implement", IssueRef("acme/shop", 4))
    gh.add_issue("acme/shop", 4, labels=["bug", "phase:specify", "phase:tasks"])

    result = _cli(project, "sync", "checkout")

    assert result.exit_code == 0, result.output
    assert sorted(gh.issue("acme/shop", 4)["labels"]) == ["bug", "phase:implement"]
    assert "phase:implement" in gh.labels("acme/shop")


def test_done_closes_and_moving_back_reopens(gh: FakeGitHub, project: Path) -> None:
    _config(project)
    _feature(project, "checkout", "done", IssueRef("acme/shop", 4))
    gh.add_issue("acme/shop", 4)

    assert _cli(project, "sync").exit_code == 0
    assert gh.issue("acme/shop", 4)["state"] == "CLOSED"
    assert ["issue", "close", "4", "--repo", "acme/shop", "--reason", "completed"] in gh.calls()

    _feature(project, "checkout", "specify", IssueRef("acme/shop", 4))  # re-specified
    assert _cli(project, "sync").exit_code == 0
    assert gh.issue("acme/shop", 4)["state"] == "OPEN"
    assert gh.issue("acme/shop", 4)["labels"] == ["phase:specify"]


def test_second_sync_makes_no_write(gh: FakeGitHub, project: Path) -> None:
    _config(project)
    _feature(project, "checkout", "done", IssueRef("acme/shop", 4))
    gh.add_issue("acme/shop", 4, labels=["phase:specify"])
    assert _cli(project, "sync").exit_code == 0
    gh.clear_log()

    result = _cli(project, "sync")

    assert result.exit_code == 0
    assert "acme/shop#4: up to date" in result.output
    assert gh.write_calls() == []


def test_sync_reports_gh_failure_and_exits_1(gh: FakeGitHub, project: Path, monkeypatch) -> None:
    _config(project)
    _feature(project, "checkout", "specify", IssueRef("acme/shop", 4))
    gh.add_issue("acme/shop", 4)
    gh.fail(monkeypatch)

    result = _cli(project, "sync")

    assert result.exit_code == 1
    assert "'checkout' (acme/shop#4)" in result.output
    assert "HTTP 502" in result.output


def test_sync_reports_missing_gh(gh: FakeGitHub, project: Path) -> None:
    _config(project)
    _feature(project, "checkout", "specify", IssueRef("acme/shop", 4))
    gh.remove()

    result = _cli(project, "sync")

    assert result.exit_code == 1
    assert "`gh` CLI is not installed" in result.output


def test_fake_gh_refuses_untargeted_calls(gh: FakeGitHub, project: Path) -> None:
    import subprocess

    untargeted = subprocess.run(["gh", "issue", "view", "4"], capture_output=True, text=True)
    placeholder = subprocess.run(["gh", "api", "repos/{owner}/{repo}/issues/4/comments"], capture_output=True, text=True)

    assert untargeted.returncode == 2
    assert placeholder.returncode == 2
