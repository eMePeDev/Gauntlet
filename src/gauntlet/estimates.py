"""`specs/<feature-id>/estimate.md` and the arithmetic of estimates. See docs/ENGINE.md.

The file is shared: the agent writes `tags`, `size` and the prose; the
engine writes the `estimates` and `actual` blocks of the front matter and
leaves every other byte alone. Pure: no git, no project state, no clock.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from statistics import median

import yaml

from gauntlet.toth import parse_front_matter

ESTIMATE_FILE = "estimate.md"
DIMENSIONS = ("area", "kind", "language", "integration")
REQUIRED_DIMENSIONS = ("area", "kind")
SIZES = ("S", "M", "L", "XL")
DEFAULT_SIZES = {"S": [1, 4], "M": [4, 12], "L": [12, 36], "XL": [36, 96]}

_TAG = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_TOP_LEVEL_KEY = re.compile(r"^([A-Za-z_][\w-]*):", re.MULTILINE)
_EMPTY_DOCUMENT = "---\n---\n\n## Key points\n"


@dataclass
class EstimateDoc:
    """What an estimate.md holds. `tags` and `size` are as written: check them with `problems`."""

    tags: object = None
    size: object = None
    estimates: dict = field(default_factory=dict)
    actual: dict | None = None


def _plain(value: object) -> object:
    """`value` with the dates YAML parsed on its own turned back into our timestamp strings."""
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc)
        return value.strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


def parse(text: str) -> EstimateDoc:
    """Raises ValueError when the front matter cannot be read."""
    data, error = parse_front_matter(text)
    if error is None:
        for key in ("estimates", "actual"):
            if data.get(key) is not None and not isinstance(data[key], dict):
                error = f"'{key}' must be a mapping"
    if error is not None:
        raise ValueError(error)
    return EstimateDoc(
        tags=data.get("tags"),
        size=data.get("size"),
        estimates=_plain(data.get("estimates") or {}),
        actual=_plain(data.get("actual")),
    )


def tag_problems(tags: object) -> list[str]:
    if not tags:
        return [f"tags are missing (give at least {' and '.join(REQUIRED_DIMENSIONS)})"]
    if not isinstance(tags, dict):
        return [f"tags must map each of {', '.join(DIMENSIONS)} to a list"]
    problems = [f"unknown tag dimension '{key}' (use {', '.join(DIMENSIONS)})" for key in tags if key not in DIMENSIONS]
    for dimension in DIMENSIONS:
        values = tags.get(dimension)
        if not values:
            if dimension in REQUIRED_DIMENSIONS:
                problems.append(f"tags.{dimension} is missing")
            continue
        if not isinstance(values, list):
            problems.append(f"tags.{dimension} must be a list")
            continue
        problems += [
            f"tags.{dimension}: '{value}' is not lowercase words joined by '-'"
            for value in values
            if not isinstance(value, str) or not _TAG.fullmatch(value)
        ]
    return problems


def problems(doc: EstimateDoc) -> list[str]:
    """What the agent still has to write or fix before the feature can be estimated."""
    found = tag_problems(doc.tags)
    if not doc.size:
        found.append(f"size is missing (one of {', '.join(SIZES)})")
    elif doc.size not in SIZES:
        found.append(f"size '{doc.size}' is not one of {', '.join(SIZES)}")
    return found


def replace_blocks(text: str | None, **blocks: dict) -> str:
    """`text` with the given engine blocks (`estimates`, `actual`) replaced or added.

    Everything else — tags, size, comments beside them, the prose — is kept
    byte for byte. No text gives a new document.
    """
    text = text or _EMPTY_DOCUMENT
    if not text.startswith("---"):
        text = "---\n---\n\n" + text
    end = text.index("\n---", 3)
    head, front, rest = text[:3], text[3 : end + 1], text[end + 1 :]
    starts = [(m.group(1), m.start()) for m in _TOP_LEVEL_KEY.finditer(front)]
    bounds = [start for _, start in starts] + [len(front)]
    kept = front[: bounds[0]]
    for (key, start), stop in zip(starts, bounds[1:]):
        if key not in blocks:
            kept += front[start:stop]
    written = yaml.safe_dump(blocks, sort_keys=False, allow_unicode=True, default_flow_style=None, width=1000)
    result = head + kept + written + rest
    before, after = parse_front_matter(text)[0], parse_front_matter(result)
    if after[1] or {k: v for k, v in after[0].items() if k not in blocks} != {
        k: v for k, v in before.items() if k not in blocks
    }:
        raise ValueError("front matter layout not supported: write each top-level key on its own line")
    return result


def size_range(size: str, configured: dict | None) -> list[float]:
    """The size's default lead-time range in hours: `[estimate]` in themis.toml, else the built-in one."""
    if configured is not None and not isinstance(configured, dict):
        raise ValueError("[estimate] in themis.toml must be a table of sizes")
    value = (configured or {}).get(size, DEFAULT_SIZES[size])
    numbers = isinstance(value, list) and all(type(item) in (int, float) for item in value)
    if not numbers or len(value) != 2 or not 0 < value[0] <= value[1]:
        raise ValueError(f"[estimate] {size} in themis.toml must be [min, max] in hours, with 0 < min <= max")
    return list(value)


WEIGHTS = {"area": 3, "kind": 2, "language": 1, "integration": 1}
BASIS_SIZE = 5  # most similar features an estimate rests on
MIN_HISTORY = 3  # fewer similar (or calibrating) features than this are not enough
CALIBRATION_WINDOW = 10
CALIBRATION_LIMITS = (0.5, 3.0)


@dataclass
class Past:
    """A feature whose actual lead time is known."""

    feature_id: str
    doc: EstimateDoc

    @property
    def hours(self) -> float:
        return self.doc.actual["lead_time_hours"]


@dataclass
class Similar:
    feature_id: str
    score: float  # 0–1
    hours: float


def is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def has_actual(doc: EstimateDoc) -> bool:
    return bool(doc.actual) and is_number(doc.actual.get("lead_time_hours"))


def tag_set(tags: object, dimension: str) -> set[str]:
    values = tags.get(dimension) if isinstance(tags, dict) else None
    return {value for value in values if isinstance(value, str)} if isinstance(values, list) else set()


def similarity(one: object, other: object) -> float:
    """Weighted tag overlap, 0–1: Jaccard per dimension; one empty on both sides does not count."""
    score = total = 0.0
    for dimension, weight in WEIGHTS.items():
        a, b = tag_set(one, dimension), tag_set(other, dimension)
        if a or b:
            total += weight
            score += weight * len(a & b) / len(a | b)
    return score / total if total else 0.0


def most_similar(tags: object, history: list[Past]) -> list[Similar]:
    """The best matches with any overlap; `history` is oldest first, and the newer wins a tie."""
    scored = [Similar(past.feature_id, similarity(tags, past.doc.tags), past.hours) for past in reversed(history)]
    return sorted((s for s in scored if s.score > 0), key=lambda s: -s.score)[:BASIS_SIZE]


def _percentile(ordered: list[float], fraction: float) -> float:
    position = (len(ordered) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def history_range(hours: list[float]) -> list[float] | None:
    """The middle half of the actual lead times (all of them below four), or None without enough."""
    if len(hours) < MIN_HISTORY:
        return None
    ordered = sorted(hours)
    if len(ordered) < 4:
        return [ordered[0], ordered[-1]]
    return [_percentile(ordered, 0.25), _percentile(ordered, 0.75)]


def usable_estimate(doc: EstimateDoc, phase: str) -> dict | None:
    """The phase's estimate block, or None when it is absent or holds no range."""
    block = doc.estimates.get(phase)
    hours = block.get("lead_time_hours") if isinstance(block, dict) else None
    if isinstance(hours, list) and len(hours) == 2 and all(is_number(h) for h in hours) and sum(hours) > 0:
        return block
    return None


def final_estimate(doc: EstimateDoc) -> dict | None:
    """The estimate the feature is judged by: `tasks` when present, else `specify`; None if unusable."""
    return usable_estimate(doc, "tasks") or usable_estimate(doc, "specify")


def estimate_ranges(doc: EstimateDoc) -> dict[str, list[float]]:
    """The range of each estimate the feature has, in the order they were made."""
    blocks = {phase: usable_estimate(doc, phase) for phase in ("specify", "tasks")}
    return {phase: block["lead_time_hours"] for phase, block in blocks.items() if block is not None}


def ratios(doc: EstimateDoc, hours: float) -> dict[str, float]:
    """Actual over the midpoint of each estimate, as it was given."""
    return {phase: round(hours / (sum(limits) / 2), 2) for phase, limits in estimate_ranges(doc).items()}


def midpoint(block: dict) -> float:
    return sum(block["lead_time_hours"]) / 2


def calibration(history: list[Past]) -> float:
    """How far off this project's estimates run: the median of actual over estimate, recent features only.

    Each estimate counts as it was **before** its own calibration. Against
    the calibrated number, a factor that works would pull the ratio to 1
    and so undo itself.
    """
    found = []
    for past in history:
        block = final_estimate(past.doc)
        if block is not None:
            applied = block.get("calibration")
            applied = applied if is_number(applied) and applied > 0 else 1.0
            found.append(past.hours / (midpoint(block) / applied))
    if len(found) < MIN_HISTORY:
        return 1.0
    low, high = CALIBRATION_LIMITS
    return round(min(max(median(found[-CALIBRATION_WINDOW:]), low), high), 2)


REPORT_WINDOW = 5
MIN_REPORT = 6  # with fewer, there is no earlier group to compare with


@dataclass
class Accuracy:
    """How close a group of features' estimates came."""

    count: int
    median_error: float  # median of |actual - midpoint| / actual, in percent
    hit_rate: float  # share of actuals inside their range, in percent


def is_hit(block: dict, hours: float) -> bool:
    low, high = block["lead_time_hours"]
    return low <= hours <= high


def accuracy(group: list[Past]) -> Accuracy:
    errors, hits = [], 0
    for past in group:
        block = final_estimate(past.doc)
        errors.append(abs(past.hours - midpoint(block)) / past.hours * 100)
        hits += is_hit(block, past.hours)
    return Accuracy(len(group), round(median(errors), 1), round(hits / len(group) * 100, 1))


def trend(history: list[Past]) -> tuple[Accuracy, Accuracy] | None:
    """The last five judged features and the up to five before them, or None without enough history."""
    judged = [past for past in history if past.hours > 0 and final_estimate(past.doc) is not None]
    if len(judged) < MIN_REPORT:
        return None
    return accuracy(judged[-REPORT_WINDOW:]), accuracy(judged[-2 * REPORT_WINDOW : -REPORT_WINDOW])
