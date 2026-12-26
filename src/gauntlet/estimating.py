"""`gauntlet estimate`: what a feature should take. See docs/ENGINE.md."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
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
    similar: list[estimates.Similar] = field(default_factory=list)  # what the history offered
    warnings: list[str] = field(default_factory=list)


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


def load_all(root: Path) -> tuple[dict[str, estimates.EstimateDoc], list[str]]:
    """Every readable estimate.md by feature id, and a warning per unreadable one."""
    docs, warnings = {}, []
    for path in sorted((root / SPECS_DIR).glob(f"*/{estimates.ESTIMATE_FILE}")):
        try:
            docs[path.parent.name] = estimates.parse(_read(path))
        except ValueError as exc:
            warnings.append(f"{path.relative_to(root).as_posix()} skipped: {exc}")
    return docs, warnings


def load_history(root: Path, without: str | None = None) -> tuple[list[estimates.Past], list[str]]:
    """Every feature with an actual lead time, in the order they were done."""
    docs, warnings = load_all(root)
    past = [estimates.Past(fid, doc) for fid, doc in docs.items() if fid != without and estimates.has_actual(doc)]
    return sorted(past, key=lambda p: str(p.doc.actual.get("at") or "")), warnings


def run_similar(root: Path, feature_id: str) -> tuple[list[estimates.Similar], list[str]]:
    """The finished features closest to this one by tags. Writes nothing."""
    _, doc = _load(root, feature_id)
    found = estimates.tag_problems(doc.tags)
    if found:
        raise EstimateError(f"{SPECS_DIR}/{feature_id}/{estimates.ESTIMATE_FILE}: " + "; ".join(found))
    history, warnings = load_history(root, without=feature_id)
    return estimates.most_similar(doc.tags, history), warnings


def run_tags(root: Path) -> tuple[dict[str, list[tuple[str, int]]], list[str]]:
    """Every tag in use per dimension with how many features use it, most used first."""
    docs, warnings = load_all(root)
    counts = {dimension: Counter() for dimension in estimates.DIMENSIONS}
    for doc in docs.values():
        for dimension, counter in counts.items():
            counter.update(estimates.tag_set(doc.tags, dimension))
    return {d: sorted(c.items(), key=lambda item: (-item[1], item[0])) for d, c in counts.items()}, warnings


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
        history, warnings = load_history(root, without=feature_id)
        similar = estimates.most_similar(doc.tags, history)
        factor = estimates.calibration(history)
        hours = estimates.history_range([s.hours for s in similar])
        basis: list[str] | str = [s.feature_id for s in similar]
        if hours is None:
            hours = estimates.size_range(doc.size, GauntletConfig.load(root).estimate_sizes)
            basis = f"size {doc.size} default, " + (
                f"only {len(similar)} similar feature(s)" if similar else "no similar feature" if history else "no history"
            )
        result = Estimate(
            phase="tasks" if "tasks" in feature.artifacts else "specify",
            lead_time_hours=[round(h * factor, 1) for h in hours],
            basis=basis,
            calibration=factor,
            similar=similar,
            warnings=warnings,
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
