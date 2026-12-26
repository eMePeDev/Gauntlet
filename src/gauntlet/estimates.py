"""`specs/<feature-id>/estimate.md` and the arithmetic of estimates. See docs/ENGINE.md.

The file is shared: the agent writes `tags`, `size` and the prose; the
engine writes the `estimates` and `actual` blocks of the front matter and
leaves every other byte alone. Pure: no git, no project state, no clock.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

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
