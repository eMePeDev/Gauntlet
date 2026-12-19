"""Reading issue comments one JSON object per line (gh-paginate-comments)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fake_gh import COMMENT_JQ, FakeGitHub
from typer.testing import CliRunner

from gauntlet import github
from gauntlet.cli import app
from gauntlet.config import GauntletConfig
from gauntlet.github import GhClient, GhError, IssueRef, _parse_comment_lines
from gauntlet.issues import PLAN_MARKER
from gauntlet.state import ArtifactState, FeatureState, ProjectState

runner = CliRunner()


def _line(**item) -> str:
    return json.dumps(item)


# --- the parser ---------------------------------------------------------------


def test_empty_output_is_no_comments() -> None:
    assert _parse_comment_lines("", "cmd") == []
    assert _parse_comment_lines("\n  \n", "cmd") == []


def test_one_line_per_comment_in_order_with_blank_lines_skipped() -> None:
    out = "\n".join([_line(id=1, body="first"), "", _line(id=2, body="two\nlines"), ""])
    assert _parse_comment_lines(out, "cmd") == [
        {"id": 1, "body": "first"},
        {"id": 2, "body": "two\nlines"},
    ]


def test_pages_printed_back_to_back_read_the_same_as_merged() -> None:
    # --jq runs per page, so "pages" are just more lines; nothing to merge.
    page1 = "\n".join(_line(id=i, body=f"c{i}") for i in range(1, 31))
    page2 = "\n".join(_line(id=i, body=f"c{i}") for i in range(31, 36))
    comments = _parse_comment_lines(page1 + "\n" + page2 + "\n", "cmd")
    assert [c["id"] for c in comments] == list(range(1, 36))


def test_extra_fields_are_dropped() -> None:
    assert _parse_comment_lines(_line(id=1, body="b", user="x"), "cmd") == [{"id": 1, "body": "b"}]


@pytest.mark.parametrize(
    "bad",
    [
        "[{not json",
        '[{"id": 1, "body": "b"}][{"id": 2, "body": "c"}]',
        '["a list"]',
        '"a string"',
        _line(body="no id"),
        _line(id=1),
        _line(id="1", body="string id"),
        _line(id=True, body="bool id"),
        _line(id=1, body=None),
    ],
)
def test_unreadable_line_is_a_gh_error(bad: str) -> None:
    with pytest.raises(GhError) as exc:
        _parse_comment_lines(_line(id=1, body="ok") + "\n" + bad, "gh api issues/comments")
    assert "gh api issues/comments" in str(exc.value)
    assert repr(bad[:80]) in str(exc.value)


def test_message_quotes_at_most_80_characters() -> None:
    bad = "x" * 200
    with pytest.raises(GhError) as exc:
        _parse_comment_lines(bad, "cmd")
    assert repr("x" * 80) in str(exc.value)
    assert "x" * 81 not in str(exc.value)


# --- the call -----------------------------------------------------------------


def test_issue_comments_sends_paginate_with_the_jq_expression(monkeypatch, tmp_path: Path) -> None:
    seen: list[list[str]] = []

    def fake_run(self, args, stdin=None):
        seen.append(args)
        return _line(id=7, body="hi") + "\n"

    monkeypatch.setattr(GhClient, "run", fake_run)
    comments = GhClient(tmp_path).issue_comments(IssueRef("acme/shop", 4))
    assert comments == [{"id": 7, "body": "hi"}]
    assert seen == [
        ["api", "repos/acme/shop/issues/4/comments", "--paginate", "--jq", ".[] | {id, body}"]
    ]
    assert "--slurp" not in seen[0]


def test_fake_gh_agrees_with_the_client_expression() -> None:
    assert COMMENT_JQ == github._COMMENT_JQ


# --- through the CLI ----------------------------------------------------------


@pytest.fixture
def gh(tmp_path: Path, monkeypatch) -> FakeGitHub:
    return FakeGitHub(tmp_path / "gh").install(monkeypatch)


def _planned_project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    docs = root / "specs/checkout"
    docs.mkdir(parents=True)
    GauntletConfig(github_issues=True, github_repo="acme/shop").save(root)
    (docs / "spec.md").write_text("# Spec\n", encoding="utf-8")
    (docs / "plan.md").write_text("# Plan\n\nStep 1.\n", encoding="utf-8")
    state = ProjectState(root=root)
    state.features["checkout"] = FeatureState(
        "checkout",
        phase="tasks",
        artifacts={"planned": ArtifactState(hash="x", approved=True)},
        issue=IssueRef("acme/shop", 4),
    )
    state.save()
    return root


def test_sync_finds_the_plan_comment_among_many(gh: FakeGitHub, tmp_path: Path) -> None:
    gh.add_issue("acme/shop", 4)
    root = _planned_project(tmp_path)
    for i in range(40):
        gh.add_comment("acme/shop", 4, f"human comment {i}\nwith a second line")
    first = runner.invoke(app, ["sync", "--path", str(root)])
    assert first.exit_code == 0, first.output
    second = runner.invoke(app, ["sync", "--path", str(root)])
    assert second.exit_code == 0, second.output
    plan = [c for c in gh.comments("acme/shop", 4) if c["body"].startswith(PLAN_MARKER)]
    assert len(plan) == 1
    assert len(gh.comments("acme/shop", 4)) == 41


def test_sync_reports_unreadable_comments_without_a_traceback(gh: FakeGitHub, tmp_path: Path) -> None:
    gh.add_issue("acme/shop", 4)
    root = _planned_project(tmp_path)
    gh.corrupt_comments("acme/shop", 4)
    result = runner.invoke(app, ["sync", "--path", str(root)])
    assert result.exit_code == 1
    assert not isinstance(result.exception, (json.JSONDecodeError, KeyError))
    assert "unreadable comment line" in result.output
    assert "Traceback" not in result.output
    assert not [c for c in gh.comments("acme/shop", 4) if c["body"].startswith(PLAN_MARKER)]


def test_link_warns_on_unreadable_comments_and_still_links(gh: FakeGitHub, tmp_path: Path) -> None:
    gh.add_issue("acme/shop", 4)
    root = _planned_project(tmp_path)
    state = ProjectState.load(root)
    state.features["checkout"].issue = None
    state.save()
    gh.corrupt_comments("acme/shop", 4)
    result = runner.invoke(app, ["link", "checkout", "acme/shop#4", "--path", str(root)])
    assert result.exit_code == 0, result.output
    assert "was not updated" in result.output
    assert "unreadable comment line" in result.output
    assert ProjectState.load(root).features["checkout"].issue == IssueRef("acme/shop", 4)
