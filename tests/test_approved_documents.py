"""An approved document may not change unless it is approved again."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import init_git_repo
from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.gates import gate_approved_documents
from gauntlet.state import ProjectState, approval_hash
from gauntlet.verdict import format_human, run_verdict

runner = CliRunner()
REPO_ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS = [("spec", "spec.md", "refined"), ("plan", "plan.md", "planned"), ("tasks", "tasks.md", "tasks")]


def _run(root: Path, *args: str):
    return runner.invoke(app, [*args, "--path", str(root)])


def _judge(root: Path):
    return gate_approved_documents(root, ProjectState.load(root), "staged")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Feature `shop`, in implement, with its three documents approved."""
    init_git_repo(tmp_path)
    docs = tmp_path / "specs/shop"
    for command, written, text in [
        (["specify", "shop", "A shop"], "spec.md", "# Spec\n"),
        (["refined", "shop"], "plan.md", "# Plan\n"),
        (["planned", "shop"], "tasks.md", "- [ ] A\n- [ ] B\n"),
    ]:
        assert _run(tmp_path, *command).exit_code == 0
        (docs / written).write_text(text, encoding="utf-8")
    assert _run(tmp_path, "approve", "shop").exit_code == 0
    return tmp_path


def _entry(root: Path, phase: str) -> dict:
    return json.loads((root / "core/state.json").read_text(encoding="utf-8"))["features"]["shop"]["artifacts"][phase]


def test_what_was_approved_passes(project: Path) -> None:
    assert _judge(project) == (True, "3 approved document(s) unchanged")


@pytest.mark.parametrize(("name", "document", "phase"), DOCUMENTS)
def test_an_edit_blocks_until_approved_again(project: Path, name: str, document: str, phase: str) -> None:
    path = project / "specs/shop" / document
    path.write_text(path.read_text(encoding="utf-8") + "\nA different scope.\n", encoding="utf-8")
    text, before = path.read_text(encoding="utf-8"), _entry(project, phase)

    passed, message = _judge(project)
    assert passed is False
    assert f"specs/shop/{document} changed (`gauntlet reapprove shop {name}`)" in message
    assert "[BLOCK] (hard) approved-documents" in format_human(run_verdict(project, "precommit"))

    result = _run(project, "reapprove", "shop", name)
    assert result.exit_code == 0, result.output
    assert _judge(project)[0] is True
    after = _entry(project, phase)
    assert after["approved_at"] == before["approved_at"] and after["hash"] == before["hash"]
    assert "reapproved_at" in after and "reapproved_at" not in before
    assert ProjectState.load(project).features["shop"].phase == "implement"
    assert path.read_text(encoding="utf-8") == text


def test_checking_a_task_is_not_a_change_but_its_text_is(project: Path) -> None:
    path = project / "specs/shop/tasks.md"
    path.write_text("- [x] A\n- [X] B\n", encoding="utf-8")
    assert _judge(project)[0] is True
    path.write_text("- [x] A, or something easier\n- [X] B\n", encoding="utf-8")
    assert _judge(project)[0] is False


def test_boxes_count_in_the_other_documents() -> None:
    assert approval_hash("planned", "- [x] a") != approval_hash("planned", "- [ ] a")


def test_deleting_a_document_blocks_and_cannot_be_approved(project: Path) -> None:
    (project / "specs/shop/plan.md").unlink()
    passed, message = _judge(project)
    assert passed is False and "plan.md deleted" in message
    assert _run(project, "reapprove", "shop", "plan").exit_code == 1


def test_done_features_are_not_judged(project: Path) -> None:
    state = ProjectState.load(project)
    state.features["shop"].phase = "done"
    state.save()
    (project / "specs/shop/spec.md").write_text("rewritten\n", encoding="utf-8")
    assert _judge(project) == (True, "0 approved document(s) unchanged")


def test_approvals_without_a_hash_are_counted_not_judged(project: Path) -> None:
    state = ProjectState.load(project)
    state.features["shop"].artifacts["planned"].approved_hash = None
    state.save()
    (project / "specs/shop/plan.md").write_text("rewritten\n", encoding="utf-8")
    passed, message = _judge(project)
    assert passed is True
    assert message == "2 approved document(s) unchanged; 1 approval(s) recorded without a hash were not checked"


def test_reapprove_refusals_record_nothing(project: Path) -> None:
    assert _run(project, "specify", "other", "Another").exit_code == 0
    (project / "specs/shop/plan.md").write_text("[NEEDS CLARIFICATION: what?]\n", encoding="utf-8")
    before = (project / "core/state.json").read_bytes()
    for args, reason in [
        (("other", "spec"), "never approved"),
        (("ghost", "spec"), "never approved"),
        (("shop", "budget"), "Unknown document"),
        (("shop", "plan"), "clarification markers"),
    ]:
        result = _run(project, "reapprove", *args)
        assert result.exit_code == 1
        assert reason in result.output
    assert (project / "core/state.json").read_bytes() == before


def test_a_missing_document_cannot_be_approved(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _run(tmp_path, "specify", "shop", "A shop")
    (tmp_path / "specs/shop/spec.md").write_text("# Spec\n", encoding="utf-8")
    _run(tmp_path, "refined", "shop")
    (tmp_path / "specs/shop/plan.md").unlink()
    result = _run(tmp_path, "planned", "shop")
    assert result.exit_code == 1 and "does not exist" in result.output
    assert not ProjectState.load(tmp_path).is_approved("shop", "planned")


def test_this_repositorys_state_round_trips(tmp_path: Path) -> None:
    original = (REPO_ROOT / "core/state.json").read_bytes()
    (tmp_path / "core").mkdir()
    (tmp_path / "core/state.json").write_bytes(original)
    ProjectState.load(tmp_path).save()
    assert (tmp_path / "core/state.json").read_bytes() == original
