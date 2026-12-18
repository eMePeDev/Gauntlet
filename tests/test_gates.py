from __future__ import annotations

from pathlib import Path

from conftest import init_git_repo, stage

from gauntlet.gates import (
    gate_clarifications_resolved,
    gate_constitution_compliance,
    gate_phase_order,
    gate_secret_scan,
    gate_task_diff_sync,
)
from gauntlet.state import ArtifactState, FeatureState, ProjectState


def _empty_state(tmp_path: Path) -> ProjectState:
    return ProjectState(root=tmp_path)


def test_gate_phase_order_passes_when_no_source_changed(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    (tmp_path / "notes.md").write_text("hello\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "notes.md")

    passed, _ = gate_phase_order(tmp_path, _empty_state(tmp_path), "staged")
    assert passed is True


def test_gate_phase_order_blocks_source_change_without_approved_feature(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")

    passed, message = gate_phase_order(tmp_path, _empty_state(tmp_path), "staged")
    assert passed is False
    assert "gauntlet specify" in message


def test_gate_phase_order_passes_with_approved_feature(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")

    state = _empty_state(tmp_path)
    state.features["demo"] = FeatureState(
        feature_id="demo", phase="implement", artifacts={"tasks": ArtifactState(hash="x", approved=True)}
    )

    passed, _ = gate_phase_order(tmp_path, state, "staged")
    assert passed is True


def test_gate_clarifications_resolved_passes_with_no_markers(tmp_path: Path) -> None:
    specs = tmp_path / "specs" / "demo"
    specs.mkdir(parents=True)
    (specs / "spec.md").write_text("# Demo\n\nAll clear.\n", encoding="utf-8")

    passed, _ = gate_clarifications_resolved(tmp_path, _empty_state(tmp_path), "staged")
    assert passed is True


def test_gate_clarifications_resolved_blocks_on_marker(tmp_path: Path) -> None:
    specs = tmp_path / "specs" / "demo"
    specs.mkdir(parents=True)
    (specs / "spec.md").write_text("- [NEEDS CLARIFICATION: what?]\n", encoding="utf-8")

    passed, message = gate_clarifications_resolved(tmp_path, _empty_state(tmp_path), "staged")
    assert passed is False
    assert "spec.md" in message


def test_gate_task_diff_sync_passes_when_no_source_changed(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    (tmp_path / "notes.md").write_text("hello\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "notes.md")

    passed, _ = gate_task_diff_sync(tmp_path, _empty_state(tmp_path), "staged")
    assert passed is True


def test_gate_task_diff_sync_blocks_stalled_implement_feature(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")
    specs = tmp_path / "specs" / "demo"
    specs.mkdir(parents=True)
    (specs / "tasks.md").write_text("- [ ] not done\n", encoding="utf-8")

    state = _empty_state(tmp_path)
    state.features["demo"] = FeatureState(feature_id="demo", phase="implement")

    passed, message = gate_task_diff_sync(tmp_path, state, "staged")
    assert passed is False
    assert "demo" in message


def test_gate_task_diff_sync_passes_with_checked_task(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")
    specs = tmp_path / "specs" / "demo"
    specs.mkdir(parents=True)
    (specs / "tasks.md").write_text("- [x] done\n", encoding="utf-8")

    state = _empty_state(tmp_path)
    state.features["demo"] = FeatureState(feature_id="demo", phase="implement")

    passed, _ = gate_task_diff_sync(tmp_path, state, "staged")
    assert passed is True


def _write_constitution(tmp_path: Path, requires_tests: bool) -> None:
    core = tmp_path / "core" / "memory"
    core.mkdir(parents=True)
    (core / "constitution.md").write_text(
        f"---\nrequires_tests: {str(requires_tests).lower()}\nversion: 1\n---\n# Constitution\n",
        encoding="utf-8",
    )


def test_gate_constitution_compliance_passes_when_not_required(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _write_constitution(tmp_path, requires_tests=False)
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")

    passed, _ = gate_constitution_compliance(tmp_path, _empty_state(tmp_path), "staged")
    assert passed is True


def test_gate_constitution_compliance_blocks_without_test_path(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _write_constitution(tmp_path, requires_tests=True)
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")

    passed, message = gate_constitution_compliance(tmp_path, _empty_state(tmp_path), "staged")
    assert passed is False
    assert "requires_tests" in message


def test_gate_constitution_compliance_passes_with_test_path(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _write_constitution(tmp_path, requires_tests=True)
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")
    (tmp_path / "test_app.py").write_text("def test_x(): pass\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")
    stage(tmp_path, tmp_path / "test_app.py")

    passed, _ = gate_constitution_compliance(tmp_path, _empty_state(tmp_path), "staged")
    assert passed is True


def test_gate_secret_scan_passes_on_clean_diff(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")

    passed, _ = gate_secret_scan(tmp_path, _empty_state(tmp_path), "staged")
    assert passed is True


def test_gate_secret_scan_blocks_on_aws_key(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    # Split so this repo's own secret-scan gate doesn't flag the fixture itself.
    fake_aws_key = "AKIA" + "ABCDEFGHIJKLMNOP"
    (tmp_path / "app.py").write_text(f"KEY = '{fake_aws_key}'\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")

    passed, message = gate_secret_scan(tmp_path, _empty_state(tmp_path), "staged")
    assert passed is False
    assert "credential" in message


def test_gate_constitution_compliance_fails_on_broken_front_matter(tmp_path: Path) -> None:
    core = tmp_path / "core" / "memory"
    core.mkdir(parents=True)
    (core / "constitution.md").write_text("---\nrequires_tests: [true\n---\n# Constitution\n", encoding="utf-8")

    passed, message = gate_constitution_compliance(tmp_path, _empty_state(tmp_path), "staged")

    assert passed is False
    assert message.startswith("core/memory/constitution.md: front matter is not valid YAML")
