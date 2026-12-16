from __future__ import annotations

from pathlib import Path

import pytest
from fake_gh import FakeGitHub
from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.config import GauntletConfig
from gauntlet.github import IssueRef
from gauntlet.issues import BLOCK_START
from gauntlet.state import FeatureState, ProjectState
from gauntlet.templates import render_spec_from_issue

runner = CliRunner()

ISSUE_BODY = "## Problem\n\nPayments fail on Fridays.\n\n- [ ] investigate\n- [x] reproduce\n"


@pytest.fixture
def gh(tmp_path: Path, monkeypatch) -> FakeGitHub:
    fake = FakeGitHub(tmp_path / "gh").install(monkeypatch)
    fake.add_issue("acme/shop", 42, title="Payments fail on Fridays", body=ISSUE_BODY, labels=["bug"])
    return fake


@pytest.fixture
def root(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    return project


def _config(root: Path, issues: bool, repo: str | None = "acme/shop") -> None:
    GauntletConfig(github_issues=issues, github_repo=repo).save(root)


def _cli(root: Path, *args: str):
    return runner.invoke(app, [*args, "--path", str(root)])


def test_render_quotes_the_body_so_it_stays_inert() -> None:
    spec = render_spec_from_issue("payments", "acme/shop#42", "Payments fail on Fridays", ISSUE_BODY)

    assert "## Summary\n\nPayments fail on Fridays\n\nImported from acme/shop#42." in spec
    source = spec.split("## Source issue\n\n", 1)[1]
    assert source.splitlines() == [
        "> ## Problem", ">", "> Payments fail on Fridays.", ">", "> - [ ] investigate", "> - [x] reproduce",
    ]
    assert spec.count("[NEEDS CLARIFICATION") == 4


def test_import_writes_spec_and_links_with_opt_in_off(gh: FakeGitHub, root: Path) -> None:
    _config(root, issues=False)

    result = _cli(root, "specify", "payments", "--from-issue", "acme/shop#42")

    assert result.exit_code == 0, result.output
    spec = (root / "specs/payments/spec.md").read_text(encoding="utf-8")
    assert "Imported from acme/shop#42." in spec
    assert "> - [ ] investigate" in spec
    state = ProjectState.load(root)
    assert state.features["payments"].issue == IssueRef("acme/shop", 42)
    assert "specify" in state.features["payments"].artifacts
    assert gh.calls() and gh.write_calls() == []  # only the read
    assert "nothing was written" in result.output


def test_short_ref_uses_the_default(gh: FakeGitHub, root: Path) -> None:
    _config(root, issues=False)

    result = _cli(root, "specify", "payments", "--from-issue", "#42")

    assert result.exit_code == 0, result.output
    assert ProjectState.load(root).features["payments"].issue == IssueRef("acme/shop", 42)


def test_refine_on_an_imported_spec_lists_the_markers(gh: FakeGitHub, root: Path) -> None:
    _config(root, issues=False)
    _cli(root, "specify", "payments", "--from-issue", "acme/shop#42")

    result = _cli(root, "refine", "payments")

    assert result.exit_code == 1
    assert result.output.count("[NEEDS CLARIFICATION") == 4


def test_import_with_opt_in_on_appends_block_below_original_text(gh: FakeGitHub, root: Path) -> None:
    _config(root, issues=True)

    result = _cli(root, "specify", "payments", "--from-issue", "acme/shop#42")

    assert result.exit_code == 0, result.output
    issue = gh.issue("acme/shop", 42)
    assert issue["body"].startswith(ISSUE_BODY.rstrip("\n") + "\n\n---\n\n" + BLOCK_START)
    assert sorted(issue["labels"]) == ["bug", "phase:specify"]


def _refused(root: Path, *args: str) -> None:
    before = (root / "core/state.json").read_bytes() if (root / "core/state.json").exists() else None
    result = _cli(root, "specify", *args)
    assert result.exit_code == 1, result.output
    after = (root / "core/state.json").read_bytes() if (root / "core/state.json").exists() else None
    assert after == before
    return result


def test_refused_when_spec_exists(gh: FakeGitHub, root: Path) -> None:
    _config(root, issues=False)
    spec = root / "specs/payments/spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("mine\n", encoding="utf-8")

    result = _refused(root, "payments", "--from-issue", "acme/shop#42")

    assert "never overwrites" in result.output
    assert spec.read_text(encoding="utf-8") == "mine\n"
    assert gh.calls() == []


def test_refused_when_issue_unreadable(gh: FakeGitHub, root: Path) -> None:
    _config(root, issues=False)

    result = _refused(root, "payments", "--from-issue", "acme/shop#404")

    assert "Cannot read acme/shop#404" in result.output
    assert not (root / "specs/payments").exists()


def test_refused_when_issue_linked_elsewhere(gh: FakeGitHub, root: Path) -> None:
    _config(root, issues=False)
    state = ProjectState(root=root)
    state.features["checkout"] = FeatureState("checkout", phase="specify", issue=IssueRef("acme/shop", 42))
    state.save()

    result = _refused(root, "payments", "--from-issue", "acme/shop#42")

    assert "already linked to feature 'checkout'" in result.output
    assert not (root / "specs/payments").exists()


@pytest.mark.parametrize("extra", [["A description"], ["--repo", "acme/shop"]])
def test_from_issue_is_exclusive_with_description_and_repo(gh: FakeGitHub, root: Path, extra: list[str]) -> None:
    _config(root, issues=False)

    _refused(root, "payments", *extra, "--from-issue", "acme/shop#42")

    assert not (root / "specs/payments").exists()
    assert gh.calls() == []
