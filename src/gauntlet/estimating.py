"""`gauntlet estimate`: what a feature should take, and what it took. See docs/ENGINE.md."""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from gauntlet import estimates, toth
from gauntlet.config import GauntletConfig
from gauntlet.gates import _run_git
from gauntlet.layout import CORE_DIR, SPECS_DIR
from gauntlet.state import STATE_FILE, FeatureState, ProjectState, utc_now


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


# What a feature really took -------------------------------------------------

_LANGUAGES = {
    ".c": "c", ".cpp": "cpp", ".cs": "csharp", ".css": "css", ".go": "go", ".html": "html", ".java": "java",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript", ".json": "json",
    ".kt": "kotlin", ".kts": "kotlin", ".md": "markdown", ".php": "php", ".ps1": "powershell", ".py": "python",
    ".rb": "ruby", ".rs": "rust", ".sh": "shell", ".sql": "sql", ".swift": "swift", ".toml": "toml",
    ".ts": "typescript", ".tsx": "typescript", ".yaml": "yaml", ".yml": "yaml",
}  # fmt: skip
_DURATION = re.compile(r"(?:(\d+)h)?\s*(?:(\d+)m)?")
_APPROVED = ("refined", "planned", "tasks")
_STATE_PATH = f"{CORE_DIR}/{STATE_FILE}"


@dataclass
class Times:
    """When the feature started, had each document approved and was done; None where unknown."""

    started: datetime | None = None
    refined: datetime | None = None
    planned: datetime | None = None
    tasks: datetime | None = None
    done: datetime | None = None


def _time(text: object) -> datetime | None:
    try:
        value = datetime.fromisoformat(str(text).strip())
    except ValueError:
        return None
    return value.astimezone(timezone.utc) if value.tzinfo is not None else None


def _state_times(feature: FeatureState) -> Times:
    approved = {phase: artifact.approved_at for phase, artifact in feature.artifacts.items()}
    return Times(
        started=_time(feature.started_at),
        refined=_time(approved.get("refined")),
        planned=_time(approved.get("planned")),
        tasks=_time(approved.get("tasks")),
        done=_time(feature.done_at),
    )


def _git_times(root: Path, feature_id: str) -> Times:
    """The same moments as commits recorded them: the spec added, then each approval and `done` in state.json."""
    times = Times()
    spec = f"{SPECS_DIR}/{feature_id}/spec.md"
    added = (_run_git(root, ["log", "--reverse", "--diff-filter=A", "--format=%aI", "--", spec]) or "").splitlines()
    if added:
        times.started = _time(added[0])
    log = _run_git(root, ["log", "--reverse", "--format=%H %aI", "--", _STATE_PATH]) or ""
    for line in log.splitlines():
        commit, _, date = line.partition(" ")
        try:
            data = json.loads(_run_git(root, ["show", f"{commit}:./{_STATE_PATH}"]) or "")["features"][feature_id]
            now = {phase: bool(data["artifacts"].get(phase, {}).get("approved")) for phase in _APPROVED}
            now["done"] = data["phase"] == "done"
        except (ValueError, KeyError, TypeError, AttributeError):
            continue  # not in this version, or a version this engine cannot read
        for name, holds in now.items():
            if not holds:
                setattr(times, name, None)
            elif getattr(times, name) is None:
                setattr(times, name, _time(date))
    return times



def _feature_times(root: Path, feature: FeatureState) -> tuple[Times, str]:
    """The times from state.json, with git filling what state does not have; and which of the two was used."""
    times = _state_times(feature)
    missing = [name for name in ("started", *_APPROVED, "done") if getattr(times, name) is None]
    source = "state"
    if missing:
        from_git = _git_times(root, feature.feature_id)
        # A spec may be committed long after it was written; cost.md noted when the work began.
        noted = [start for start, _, _ in _cost_rows(root, feature.feature_id) if start is not None]
        from_git.started = min([*noted, *([from_git.started] if from_git.started else [])], default=None)
        for name in missing:
            if getattr(from_git, name) is not None:
                setattr(times, name, getattr(from_git, name))
                source = "git"
    return times, source


def _hours(start: datetime, end: datetime) -> float:
    return round((end - start).total_seconds() / 3600, 1)


def _phase_hours(times: Times) -> dict[str, float]:
    """Each phase from the end of the one before it to its own approval; one that cannot be told is left out."""
    ends = [("specify", times.refined), ("planned", times.planned), ("tasks", times.tasks), ("implement", times.done)]
    hours, start = {}, times.started
    for phase, end in ends:
        if start is not None and end is not None and end >= start:
            hours[phase] = _hours(start, end)
        start = end
    return hours


def _cost_rows(root: Path, feature_id: str) -> list[tuple[datetime | None, datetime | None, str]]:
    """Start, finish and written duration of each row of the feature's cost.md."""
    path = root / SPECS_DIR / feature_id / "cost.md"
    if not path.exists():
        return []
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
    return [(_time(cells[1]), _time(cells[2]), cells[3]) for cells in rows if len(cells) >= 4]


def _agent_minutes(root: Path, feature_id: str) -> int | None:
    """The sum of cost.md's rows: finish minus start, else the written duration. None without a usable row."""
    minutes = []
    for start, end, written in _cost_rows(root, feature_id):
        duration = _DURATION.fullmatch(written)
        if start is not None and end is not None and end >= start:
            minutes.append((end - start).total_seconds() / 60)
        elif duration and any(duration.groups()):
            minutes.append(int(duration.group(1) or 0) * 60 + int(duration.group(2) or 0))
    return round(sum(minutes)) if minutes else None


def _changes(root: Path, feature_id: str) -> dict:
    """What the feature's commits — those that changed its tasks.md — did outside specs/ and state.json."""
    commits = (_run_git(root, ["log", "--format=%H", "--", f"{SPECS_DIR}/{feature_id}/tasks.md"]) or "").split()
    if not commits:
        return {}
    show = ["-c", "core.quotePath=false", "show", "--numstat", "--no-renames", "--relative", "--format=", *commits]
    files, lines = set(), 0
    for row in (_run_git(root, show) or "").splitlines():
        parts = row.split("\t", 2)
        if len(parts) != 3 or parts[2].startswith(f"{SPECS_DIR}/") or parts[2] == _STATE_PATH:
            continue
        files.add(parts[2])
        lines += sum(int(count) for count in parts[:2] if count.isdigit())  # '-' for a binary file
    flows = toth.load_flows(root)
    areas = set()
    for file in files:
        covering = {flow.module for flow, _ in toth.flows_covering(flows, [file])}
        areas |= covering or {"/".join(file.split("/")[:-1][:2]) or "root"}
    return {
        "files_changed": len(files),
        "lines_changed": lines,
        "languages": sorted({_LANGUAGES[suffix] for f in files if (suffix := Path(f).suffix.lower()) in _LANGUAGES}),
        "areas": sorted(areas),
    }


def write_actual(root: Path, feature_id: str) -> dict:
    """Measure a `done` feature and write its `actual` block, replacing any earlier one."""
    feature = _feature(root, feature_id)
    if feature.phase != "done":
        raise EstimateError(f"'{feature_id}' is not done yet (current: {feature.phase}).")
    times, source = _feature_times(root, feature)
    if times.started is None or times.done is None or times.done < times.started:
        raise EstimateError(f"cannot tell from state.json or git when '{feature_id}' started and was done.")
    path = estimate_path(root, feature_id)
    text, doc = _load(root, feature_id) if path.exists() else (None, estimates.EstimateDoc())
    actual = {"lead_time_hours": _hours(times.started, times.done), "phase_hours": _phase_hours(times)}
    minutes = _agent_minutes(root, feature_id)
    if minutes is not None:
        actual["agent_minutes"] = minutes
    actual.update(_changes(root, feature_id))
    ratios = estimates.ratios(doc, actual["lead_time_hours"])
    if ratios:
        actual["ratio"] = ratios
    actual["source"] = source
    actual["at"] = times.done.strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        text = estimates.replace_blocks(text, actual=actual)
    except ValueError as exc:
        raise EstimateError(f"{path.relative_to(root).as_posix()}: {exc}")
    _write(path, text)
    return actual


def run_backfill(root: Path) -> tuple[list[tuple[str, dict]], list[str]]:
    """Measure every `done` feature that has no `actual` block yet; one that cannot be is a warning."""
    written, warnings = [], []
    for feature_id, feature in ProjectState.load(root).features.items():
        if feature.phase != "done":
            continue
        try:
            if estimate_path(root, feature_id).exists() and _load(root, feature_id)[1].actual is not None:
                continue
            written.append((feature_id, write_actual(root, feature_id)))
        except EstimateError as exc:
            warnings.append(f"{feature_id} skipped: {exc}")
    return written, warnings
