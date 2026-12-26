"""`gauntlet estimate`: what a feature should take. See docs/ENGINE.md."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from gauntlet import estimates
from gauntlet.config import GauntletConfig
from gauntlet.layout import SPECS_DIR
from gauntlet.state import FeatureState, ProjectState, utc_now


class EstimateError(Exception):
    """Something the user has to fix; the message says what."""


@dataclass
class Estimate:
    phase: str  # the block written: "specify" or "tasks"
    lead_time_hours: list[float]
    basis: list[str] | str
    calibration: float


def estimate_path(root: Path, feature_id: str) -> Path:
    return root / SPECS_DIR / feature_id / estimates.ESTIMATE_FILE


def _read(path: Path) -> str:
    with path.open(encoding="utf-8", newline="") as file:  # newline="": keep the file's own line endings
        return file.read()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        file.write(text)


def _feature(root: Path, feature_id: str) -> FeatureState:
    feature = ProjectState.load(root).features.get(feature_id)
    if feature is None:
        raise EstimateError(f"No feature '{feature_id}' — run `gauntlet specify {feature_id}` first.")
    return feature


def _load(root: Path, feature_id: str) -> tuple[str, estimates.EstimateDoc]:
    path = estimate_path(root, feature_id)
    name = path.relative_to(root).as_posix()
    if not path.exists():
        raise EstimateError(f"{name} is missing: write its tags and size first (see the `estimate` skill).")
    text = _read(path)
    try:
        return text, estimates.parse(text)
    except ValueError as exc:
        raise EstimateError(f"{name}: {exc}")


def run_estimate(root: Path, feature_id: str) -> Estimate:
    """Estimate the feature and write the block of its current phase."""
    feature = _feature(root, feature_id)
    if feature.phase == "done":
        raise EstimateError(f"'{feature_id}' is done: an estimate made now would only copy what it took.")
    text, doc = _load(root, feature_id)
    found = estimates.problems(doc)
    if found:
        raise EstimateError(f"{SPECS_DIR}/{feature_id}/{estimates.ESTIMATE_FILE}: " + "; ".join(found))
    try:
        hours = estimates.size_range(doc.size, GauntletConfig.load(root).estimate_sizes)
        result = Estimate(
            phase="tasks" if "tasks" in feature.artifacts else "specify",
            lead_time_hours=hours,
            basis=f"size {doc.size} default, no history",
            calibration=1.0,
        )
        block = {
            "lead_time_hours": result.lead_time_hours,
            "basis": result.basis,
            "calibration": result.calibration,
            "at": utc_now(),
        }
        text = estimates.replace_blocks(text, estimates={**doc.estimates, result.phase: block})
    except ValueError as exc:
        raise EstimateError(str(exc))
    _write(estimate_path(root, feature_id), text)
    return result
