from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from conftest import init_git_repo
from fake_gh import FakeGitHub
from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.config import GauntletConfig
from gauntlet.github import IssueRef
from gauntlet.issues import BLOCK_START
from gauntlet.state import ProjectState

runner = CliRunner()

SPEC = "# Feature Specification: checkout\n\nPay for things.\n"
PLAN = "# Plan\n\nStep 1.\n"
TASKS = "# Tasks\n\n- [ ] **A — cart.**\n- [ ] **B — pay.**\n"


@pytest.fixture
def gh(tmp_path: Path, monkeypatch) -> FakeGitHub:
    return FakeGitHub(tmp_path / "gh").install(monkeypatch)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    init_git_repo(project)
    return project


def _config(root: Path, issues: bool = True, repo: str | None = None) -> None:
    GauntletConfig(github_issues=issues, github_repo=repo).save(root)


def _cli(root: Path, *args: str):
    return runner.invoke(app, [*args, "--path", str(root)])


def _warnings(output: str) -> list[str]:
    """Issue-sync warnings; the repository up-to-date check's own warning is tested elsewhere."""
    return [
        line
        for line in output.splitlines()
        if line.startswith("warning:") and not line.startswith("warning: repository up-to-date check")
    ]


def _lifecycle(root: Path) -> list:
    """specify → approve with each document filled in before its approval."""
    docs = root / "specs/checkout"
    results = [_cli(root, "specify", "checkout", "Checkout flow\nmore detail")]
    (docs / "spec.md").write_text(SPEC, encoding="utf-8")
    results.append(_cli(root, "refine", "checkout"))
    results.append(_cli(root, "refined", "checkout"))
    (docs / "plan.md").write_text(PLAN, encoding="utf-8")
    results.append(_cli(root, "planned", "checkout"))
    (docs / "tasks.md").write_text(TASKS, encoding="utf-8")
    results.append(_cli(root, "approve", "checkout"))
    return results


# --- creation on specify ------------------------------------------------------


def test_specify_with_repo_creates_and_links_there(gh: FakeGitHub, root: Path) -> None:
    _config(root, repo="acme/default")

    result = _cli(root, "specify", "checkout", "Checkout flow\nsecond line", "--repo", "acme/shop")

    assert result.exit_code == 0, result.output
    assert "Created acme/shop#1" in result.output
    issue = gh.issue("acme/shop", 1)
    assert issue["title"] == "checkout: Checkout flow"
    assert issue["body"].startswith(BLOCK_START)
    assert issue["labels"] == ["phase:specify"]
    assert ProjectState.load(root).features["checkout"].issue == IssueRef("acme/shop", 1)
    assert gh.issues("acme/default") == {}


def test_specify_uses_the_default_repo(gh: FakeGitHub, root: Path) -> None:
    _config(root, repo="acme/shop")

    result = _cli(root, "specify", "checkout")

    assert result.exit_code == 0, result.output
    assert gh.issue("acme/shop", 1)["title"] == "checkout"
    assert ProjectState.load(root).features["checkout"].issue == IssueRef("acme/shop", 1)


def test_specify_without_target_writes_spec_warns_and_calls_nothing(gh: FakeGitHub, root: Path) -> None:
    _config(root, repo=None)

    result = _cli(root, "specify", "checkout", "Checkout")

    assert result.exit_code == 0
    assert (root / "specs/checkout/spec.md").exists()
    assert len(_warnings(result.output)) == 1
    assert "no target repository" in result.output
    assert gh.calls() == []


def test_specify_with_opt_in_off_ignores_repo_with_a_warning(gh: FakeGitHub, root: Path) -> None:
    _config(root, issues=False)

    result = _cli(root, "specify", "checkout", "Checkout", "--repo", "acme/shop")

    assert result.exit_code == 0
    assert len(_warnings(result.output)) == 1
    assert gh.calls() == []
    assert ProjectState.load(root).features["checkout"].issue is None


def test_specify_with_malformed_repo_warns(gh: FakeGitHub, root: Path) -> None:
    _config(root)

    result = _cli(root, "specify", "checkout", "Checkout", "--repo", "not-a-repo")

    assert result.exit_code == 0
    assert "--repo must be" in result.output
    assert gh.calls() == []


# --- auto-sync through the lifecycle -------------------------------------------


def test_full_lifecycle_leaves_issue_at_implement_with_checklist(gh: FakeGitHub, root: Path) -> None:
    _config(root, repo="acme/shop")

    results = _lifecycle(root)

    assert [r.exit_code for r in results] == [0, 0, 0, 0, 0], [r.output for r in results]
    issue = gh.issue("acme/shop", 1)
    assert issue["labels"] == ["phase:implement"]
    assert "Pay for things." in issue["body"]
    assert "## Tasks\n\n- [ ] **A — cart.**\n- [ ] **B — pay.**" in issue["body"]
    assert [c["body"].splitlines()[1] for c in gh.comments("acme/shop", 1)] == ["# Plan"]


def test_done_closes_the_issue(gh: FakeGitHub, root: Path) -> None:
    _config(root, repo="acme/shop")
    _lifecycle(root)
    tasks = root / "specs/checkout/tasks.md"
    tasks.write_text(TASKS.replace("- [ ]", "- [x]"), encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "work"], cwd=root, check=True)

    result = _cli(root, "done", "checkout")

    assert result.exit_code == 0, result.output
    issue = gh.issue("acme/shop", 1)
    assert issue["state"] == "CLOSED"
    assert issue["labels"] == ["phase:done"]
    assert "- [x] **B — pay.**" in issue["body"]


@pytest.mark.parametrize("breakage", ["absent", "failing"])
def test_gh_trouble_never_changes_exit_codes(gh: FakeGitHub, root: Path, monkeypatch, breakage: str) -> None:
    _config(root, repo="acme/shop")
    assert _cli(root, "specify", "checkout", "Checkout").exit_code == 0  # linked while gh works
    if breakage == "absent":
        gh.remove()
    else:
        gh.fail(monkeypatch)

    docs = root / "specs/checkout"
    (docs / "spec.md").write_text(SPEC, encoding="utf-8")
    steps = [("refine", "checkout"), ("refined", "checkout"), ("plan", "checkout")]
    results = [_cli(root, *step) for step in steps]
    (docs / "plan.md").write_text(PLAN, encoding="utf-8")
    results.append(_cli(root, "planned", "checkout"))
    results.append(_cli(root, "tasks", "checkout"))
    (docs / "tasks.md").write_text(TASKS, encoding="utf-8")
    results.append(_cli(root, "approve", "checkout"))
    results.append(_cli(root, "implement", "checkout"))
    results.append(_cli(root, "specify", "checkout", "Checkout again"))

    for result in results:
        assert result.exit_code == 0, result.output
        warnings = _warnings(result.output)
        assert len(warnings) == 1, result.output
        assert warnings[0].endswith("run `gauntlet sync checkout` to catch up.")


def test_creation_failure_is_one_warning(gh: FakeGitHub, root: Path, monkeypatch) -> None:
    _config(root, repo="acme/shop")
    gh.fail(monkeypatch)

    result = _cli(root, "specify", "checkout", "Checkout")

    assert result.exit_code == 0
    assert len(_warnings(result.output)) == 1
    assert "gauntlet link checkout acme/shop#<n>" in result.output
    assert ProjectState.load(root).features["checkout"].issue is None


def test_unlinked_feature_is_not_synced_after_specify(gh: FakeGitHub, root: Path) -> None:
    _config(root, repo=None)
    _cli(root, "specify", "checkout", "Checkout")  # no target: unlinked
    (root / "specs/checkout/spec.md").write_text(SPEC, encoding="utf-8")
    gh.clear_log()

    result = _cli(root, "refined", "checkout")

    assert result.exit_code == 0
    assert _warnings(result.output) == []
    assert gh.calls() == []


def test_verdict_never_calls_gh(gh: FakeGitHub, root: Path) -> None:
    _config(root, repo="acme/shop")
    _lifecycle(root)
    gh.clear_log()

    _cli(root, "verdict", "--stage", "precommit")
    _cli(root, "verdict", "--stage", "ci")

    assert gh.calls() == []
