"""Spec-driven-development phase commands. See docs/ENGINE.md for the contract."""

from __future__ import annotations

from pathlib import Path

from gauntlet.github import IssueRef
from gauntlet.layout import SPECS_DIR
from gauntlet.state import ProjectState
from gauntlet.templates import (
    CLARIFY_MARKER,
    render_plan,
    render_spec,
    render_spec_from_issue,
    render_tasks,
    write_artifact,
)
from gauntlet.verdict import format_human, run_verdict, verdict_passed


def run_specify(root: Path, feature_id: str, description: str) -> Path:
    content = render_spec(feature_id, description)
    path = root / SPECS_DIR / feature_id / "spec.md"
    write_artifact(path, content)
    ProjectState.load(root).record_artifact(feature_id, "specify", content)
    return path


def run_specify_from_issue(root: Path, feature_id: str, ref: IssueRef, title: str, body: str) -> Path:
    """Write spec.md from an issue and link the feature to it. Never overwrites a spec."""
    path = root / SPECS_DIR / feature_id / "spec.md"
    if path.exists():
        raise FileExistsError(f"{path.relative_to(root)} already exists — importing never overwrites a spec.")
    content = render_spec_from_issue(feature_id, str(ref), title, body)
    write_artifact(path, content)
    state = ProjectState.load(root)
    state.record_artifact(feature_id, "specify", content)
    state.features[feature_id].issue = ref
    state.save()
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


def unchecked_tasks(root: Path, feature_id: str) -> list[str] | None:
    """Every still-unchecked `- [ ]` line of the feature's tasks.md, or None if it has none."""
    path = root / SPECS_DIR / feature_id / "tasks.md"
    if not path.exists():
        return None
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
            if line.lstrip().startswith("- [ ]")]


def run_done(root: Path, feature_id: str) -> list[str]:
    """Move a feature from `implement` to the terminal `done` phase.

    Returns the reasons it was refused (state untouched), or `[]` once the
    feature is `done`: every task checked and `gauntlet verdict --stage ci`
    passing on this repository's current range.
    """
    state = ProjectState.load(root)
    feature = state.features.get(feature_id)
    if feature is None or feature.phase != "implement":
        current = feature.phase if feature else "not specified"
        return [
            f"'{feature_id}' is not in the implement phase (current: {current}) — "
            f"run `gauntlet approve {feature_id}` first."
        ]
    unchecked = unchecked_tasks(root, feature_id)
    if unchecked is None:
        return [f"No tasks.md found for '{feature_id}' — run `gauntlet tasks {feature_id}` first."]
    if unchecked:
        return [f"{len(unchecked)} task(s) still unchecked in specs/{feature_id}/tasks.md:"] + [
            f"  {line}" for line in unchecked
        ]
    results = run_verdict(root, "ci")
    if not verdict_passed(results):
        blocking = [line for line in format_human(results).splitlines() if line.startswith("[BLOCK]")]
        return ["`gauntlet verdict --stage ci` does not pass:"] + [f"  {line}" for line in blocking]
    feature.phase = "done"
    state.save()
    return []
