"""Spec-driven-development phase commands. See docs/ENGINE.md for the contract."""

from __future__ import annotations

from pathlib import Path

from gauntlet.layout import SPECS_DIR
from gauntlet.state import ProjectState
from gauntlet.templates import CLARIFY_MARKER, render_plan, render_spec, render_tasks, write_artifact


def run_specify(root: Path, feature_id: str, description: str) -> Path:
    content = render_spec(feature_id, description)
    path = root / SPECS_DIR / feature_id / "spec.md"
    write_artifact(path, content)
    ProjectState.load(root).record_artifact(feature_id, "specify", content)
    return path


def run_refine(root: Path, feature_id: str) -> tuple[list[str], Path]:
    path = root / SPECS_DIR / feature_id / "spec.md"
    if not path.exists():
        raise FileNotFoundError(
            f"No spec found for '{feature_id}' — run `gauntlet specify {feature_id}` first."
        )
    content = path.read_text(encoding="utf-8")
    remaining = [line.strip() for line in content.splitlines() if CLARIFY_MARKER in line]
    ProjectState.load(root).record_artifact(feature_id, "refined", content)
    return remaining, path


def run_plan(root: Path, feature_id: str) -> Path:
    content = render_plan(feature_id)
    path = root / SPECS_DIR / feature_id / "plan.md"
    write_artifact(path, content)
    ProjectState.load(root).record_artifact(feature_id, "planned", content)
    return path


def run_tasks(root: Path, feature_id: str) -> Path:
    content = render_tasks(feature_id)
    path = root / SPECS_DIR / feature_id / "tasks.md"
    write_artifact(path, content)
    ProjectState.load(root).record_artifact(feature_id, "tasks", content)
    return path


def run_implement(root: Path, feature_id: str) -> None:
    state = ProjectState.load(root)
    state.features[feature_id].phase = "implement"
    state.save()
