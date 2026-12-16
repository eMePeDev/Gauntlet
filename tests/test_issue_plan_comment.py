from __future__ import annotations

from pathlib import Path

import pytest
from fake_gh import FakeGitHub
from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.config import GauntletConfig
from gauntlet.github import IssueRef
from gauntlet.issues import PLAN_MARKER
from gauntlet.state import ArtifactState, FeatureState, ProjectState

runner = CliRunner()


@pytest.fixture
def gh(tmp_path: Path, monkeypatch) -> FakeGitHub:
    return FakeGitHub(tmp_path / "gh").install(monkeypatch)


def _project(tmp_path: Path, plan_approved: bool) -> Path:
    root = tmp_path / "project"
    docs = root / "specs/checkout"
    docs.mkdir(parents=True)
    GauntletConfig(github_issues=True, github_repo="acme/shop").save(root)
    (docs / "spec.md").write_text("# Spec\n", encoding="utf-8")
    (docs / "plan.md").write_text("# Plan\n\nStep 1.\n", encoding="utf-8")
    state = ProjectState(root=root)
    state.features["checkout"] = FeatureState(
        "checkout",
        phase="tasks" if plan_approved else "planned",
        artifacts={"planned": ArtifactState(hash="x", approved=plan_approved)},
        issue=IssueRef("acme/shop", 4),
    )
    state.save()
    return root


def _sync(root: Path):
    return runner.invoke(app, ["sync", "--path", str(root)])


def _plan_comments(gh: FakeGitHub) -> list[dict]:
    return [c for c in gh.comments("acme/shop", 4) if c["body"].startswith(PLAN_MARKER)]


def test_first_sync_after_planned_posts_one_plan_comment(gh: FakeGitHub, tmp_path: Path) -> None:
    root = _project(tmp_path, plan_approved=True)
    gh.add_issue("acme/shop", 4)

    result = _sync(root)

    assert result.exit_code == 0, result.output
    comments = _plan_comments(gh)
    assert len(comments) == 1
    assert comments[0]["body"] == f"{PLAN_MARKER}\n# Plan\n\nStep 1."


def test_changed_plan_edits_the_same_comment(gh: FakeGitHub, tmp_path: Path) -> None:
    root = _project(tmp_path, plan_approved=True)
    gh.add_issue("acme/shop", 4)
    assert _sync(root).exit_code == 0
    comment_id = _plan_comments(gh)[0]["id"]
    (root / "specs/checkout/plan.md").write_text("# Plan\n\nStep 1, revised.\n", encoding="utf-8")

    assert _sync(root).exit_code == 0

    comments = _plan_comments(gh)
    assert len(gh.comments("acme/shop", 4)) == 1
    assert comments[0]["id"] == comment_id
    assert comments[0]["body"].endswith("Step 1, revised.")


def test_human_comments_are_untouched(gh: FakeGitHub, tmp_path: Path) -> None:
    root = _project(tmp_path, plan_approved=True)
    gh.add_issue("acme/shop", 4)
    human = "Looks good — but what about refunds?\n\n" + PLAN_MARKER + " mentioned mid-comment"
    gh.add_comment("acme/shop", 4, human)

    assert _sync(root).exit_code == 0
    (root / "specs/checkout/plan.md").write_text("# Plan v2\n", encoding="utf-8")
    assert _sync(root).exit_code == 0

    bodies = [c["body"] for c in gh.comments("acme/shop", 4)]
    assert bodies[0] == human
    assert len(bodies) == 2


def test_unapproved_plan_posts_nothing(gh: FakeGitHub, tmp_path: Path) -> None:
    root = _project(tmp_path, plan_approved=False)
    gh.add_issue("acme/shop", 4)

    assert _sync(root).exit_code == 0

    assert gh.comments("acme/shop", 4) == []
    assert not any(call[:2] == ["issue", "comment"] for call in gh.calls())


def test_second_sync_with_plan_writes_nothing(gh: FakeGitHub, tmp_path: Path) -> None:
    root = _project(tmp_path, plan_approved=True)
    gh.add_issue("acme/shop", 4)
    assert _sync(root).exit_code == 0
    gh.clear_log()

    assert _sync(root).exit_code == 0

    assert gh.write_calls() == []
