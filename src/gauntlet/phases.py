"""Spec-driven-development phase commands. See docs/ENGINE.md for the contract."""

from __future__ import annotations

from pathlib import Path

from gauntlet.layout import SPECS_DIR
from gauntlet.state import ProjectState
from gauntlet.templates import render_spec, write_artifact


def run_specify(root: Path, feature_id: str, description: str) -> Path:
    content = render_spec(feature_id, description)
    path = root / SPECS_DIR / feature_id / "spec.md"
    write_artifact(path, content)
    ProjectState.load(root).record_artifact(feature_id, "specify", content)
    return path
