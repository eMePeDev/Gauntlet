from __future__ import annotations

from pathlib import Path

import pytest
from fake_gh import FakeGitHub
from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.config import GauntletConfig
from gauntlet.github import IssueRef
from gauntlet.issues import BLOCK_END, BLOCK_START, merge_block, normalize, task_mirror
from gauntlet.state import ArtifactState, FeatureState, ProjectState

runner = CliRunner()

HUMAN = "Reported by a user.\n\nSteps:\n1. open the page\n"


def _block(content: str) -> str:
    return f"{BLOCK_START}\n{content}\n{BLOCK_END}"


# --- merge_block --------------------------------------------------------------


def test_create_on_empty_body() -> None:
    body, warning = merge_block("", "spec")
    assert body == _block("spec")
    assert warning is None


def test_append_below_existing_text_after_a_rule() -> None:
    body, warning = merge_block(HUMAN, "spec")
    assert body.startswith(HUMAN)  # outside text byte-identical
    assert body == HUMAN + "\n\n---\n\n" + _block("spec")
    assert warning is None


def test_replace_only_inside_the_markers() -> None:
    before, after = "Intro by a human.\n\n", "\n\nFooter by a human."
    existing = before + _block("old spec") + after

    body, warning = merge_block(existing, "new spec")

    assert body == before + _block("new spec") + after
    assert warning is None


def test_re_append_after_the_block_was_deleted() -> None:
    body, warning = merge_block(HUMAN.rstrip(), "spec")
    assert body == HUMAN.rstrip() + "\n\n---\n\n" + _block("spec")
    assert warning is None


@pytest.mark.parametrize(
    "damaged",
    [
        f"text\n{BLOCK_START}\nhalf a block",  # end missing
        f"text\nhalf a block\n{BLOCK_END}",  # start missing
        f"{BLOCK_END}\nx\n{BLOCK_START}",  # out of order
    ],
)
def test_damaged_markers_warn_and_append_fresh_block(damaged: str) -> None:
    body, warning = merge_block(damaged, "spec")

    assert body == damaged + "\n\n---\n\n" + _block("spec")
    assert warning and "damaged" in warning


def test_damaged_markers_do_not_grow_the_body_on_every_sync() -> None:
    damaged = f"text\n{BLOCK_START}\nhalf a block"
    first, _ = merge_block(damaged, "spec v1")

    second, warning = merge_block(first, "spec v2")

    assert second == damaged + "\n\n---\n\n" + _block("spec v2")
    assert warning and "last complete block" in warning


def test_markers_mentioned_inline_do_not_count() -> None:
    existing = f"Gauntlet owns the text between `{BLOCK_START}` and `{BLOCK_END}`."

    body, warning = merge_block(existing, "spec")

    assert body == existing + "\n\n---\n\n" + _block("spec")
    assert warning is None


def test_normalize_ignores_trailing_newlines_and_crlf() -> None:
    assert normalize("a\r\nb\n\n") == normalize("a\nb")


def test_task_mirror_keeps_checkbox_and_bold_title() -> None:
    tasks = (
        "# Tasks\n\n"
        "- [x] **A — first.** Long description\n      continuing here.\n"
        "- [ ] **B — second.** More.\n"
        "- [ ] plain task line\n"
        "Not a task.\n"
    )
    assert task_mirror(tasks) == ["- [x] **A — first.**", "- [ ] **B — second.**", "- [ ] plain task line"]


# --- through sync --------------------------------------------------------------


@pytest.fixture
def gh(tmp_path: Path, monkeypatch) -> FakeGitHub:
    return FakeGitHub(tmp_path / "gh").install(monkeypatch)


def _project(tmp_path: Path, tasks_approved: bool) -> Path:
    root = tmp_path / "project"
    docs = root / "specs/checkout"
    docs.mkdir(parents=True)
    GauntletConfig(github_issues=True, github_repo="acme/shop").save(root)
    (docs / "spec.md").write_text("# Feature Specification: checkout\n\nPay for things.\n", encoding="utf-8")
    (docs / "tasks.md").write_text(
        "# Tasks\n\n- [ ] **A — cart.** Build it.\n- [ ] **B — pay.** Charge it.\n", encoding="utf-8"
    )
    state = ProjectState(root=root)
    state.features["checkout"] = FeatureState(
        "checkout",
        phase="implement" if tasks_approved else "tasks",
        artifacts={"tasks": ArtifactState(hash="x", approved=tasks_approved)},
        issue=IssueRef("acme/shop", 4),
    )
    state.save()
    return root


def _sync(root: Path):
    return runner.invoke(app, ["sync", "--path", str(root)])


def test_block_holds_spec_and_task_mirror_once_tasks_approved(gh: FakeGitHub, tmp_path: Path) -> None:
    root = _project(tmp_path, tasks_approved=True)
    gh.add_issue("acme/shop", 4, body=HUMAN)

    assert _sync(root).exit_code == 0
    body = gh.issue("acme/shop", 4)["body"]

    assert body.startswith(HUMAN.rstrip("\n"))
    assert "Pay for things." in body
    assert "## Tasks\n\n- [ ] **A — cart.**\n- [ ] **B — pay.**\n" + BLOCK_END in body


def test_no_task_mirror_before_tasks_are_approved(gh: FakeGitHub, tmp_path: Path) -> None:
    root = _project(tmp_path, tasks_approved=False)
    gh.add_issue("acme/shop", 4)

    assert _sync(root).exit_code == 0

    assert "## Tasks" not in gh.issue("acme/shop", 4)["body"]


def test_checking_a_task_flips_exactly_that_line(gh: FakeGitHub, tmp_path: Path) -> None:
    root = _project(tmp_path, tasks_approved=True)
    gh.add_issue("acme/shop", 4, body=HUMAN)
    assert _sync(root).exit_code == 0
    before = gh.issue("acme/shop", 4)["body"]
    tasks = root / "specs/checkout/tasks.md"
    tasks.write_text(tasks.read_text(encoding="utf-8").replace("- [ ] **A", "- [x] **A"), encoding="utf-8")

    assert _sync(root).exit_code == 0
    after = gh.issue("acme/shop", 4)["body"]

    changed = [(b, a) for b, a in zip(before.splitlines(), after.splitlines()) if b != a]
    assert changed == [("- [ ] **A — cart.**", "- [x] **A — cart.**")]


def test_second_sync_writes_nothing_despite_stripped_newline(gh: FakeGitHub, tmp_path: Path) -> None:
    root = _project(tmp_path, tasks_approved=True)
    gh.add_issue("acme/shop", 4, body=HUMAN)
    assert _sync(root).exit_code == 0
    gh.clear_log()

    result = _sync(root)

    assert result.exit_code == 0
    assert gh.write_calls() == []
    assert "up to date" in result.output


def test_spec_that_mentions_the_markers_syncs_stably(gh: FakeGitHub, tmp_path: Path) -> None:
    root = _project(tmp_path, tasks_approved=False)
    spec = root / "specs/checkout/spec.md"
    spec.write_text(f"Owns the text between `{BLOCK_START}` and\n{BLOCK_END}\nas a bare line.\n", encoding="utf-8")
    gh.add_issue("acme/shop", 4)
    assert _sync(root).exit_code == 0
    gh.clear_log()

    result = _sync(root)

    assert gh.write_calls() == []
    assert "warning" not in result.output
