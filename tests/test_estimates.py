"""estimate.md's format and the arithmetic of estimates: pure, no project needed."""

from __future__ import annotations

import pytest

from gauntlet import estimates

DOC = """---
# chosen at specify
tags:
  area: [cli,   issues]   # odd spacing on purpose
  kind: [new-command]
size: M
estimates:
  specify: {lead_time_hours: [4, 12], basis: x, calibration: 1.0, at: 2026-12-20T14:05:00Z}
---

## Key points

- Ünïcode, trailing spaces   
--- not a delimiter
"""


def test_replacing_a_block_keeps_every_other_byte() -> None:
    result = estimates.replace_blocks(DOC, estimates={"tasks": {"lead_time_hours": [1, 2]}})

    agent_part, engine_part = DOC.split("estimates:")
    assert result.startswith(agent_part)
    assert result.endswith(engine_part[engine_part.index("---\n") :])
    assert estimates.parse(result).estimates == {"tasks": {"lead_time_hours": [1, 2]}}


def test_replacing_keeps_crlf_line_endings() -> None:
    text = "---\r\ntags: {area: [cli], kind: [fix]}\r\nsize: S\r\n---\r\n\r\nProse\r\n"

    result = estimates.replace_blocks(text, actual={"lead_time_hours": 2.0})

    assert result.startswith("---\r\ntags: {area: [cli], kind: [fix]}\r\nsize: S\r\n")
    assert result.endswith("---\r\n\r\nProse\r\n")


def test_adding_one_block_keeps_the_other() -> None:
    result = estimates.replace_blocks(DOC, actual={"lead_time_hours": 6.2})

    doc = estimates.parse(result)
    assert doc.actual == {"lead_time_hours": 6.2}
    assert doc.estimates["specify"]["at"] == "2026-12-20T14:05:00Z"  # not a datetime


def test_no_text_gives_a_new_document() -> None:
    result = estimates.replace_blocks(None, actual={"lead_time_hours": 6.2})

    assert estimates.parse(result).actual == {"lead_time_hours": 6.2}
    assert result.endswith("## Key points\n")


def test_one_line_front_matter_is_refused_rather_than_damaged() -> None:
    with pytest.raises(ValueError, match="own line"):
        estimates.replace_blocks("---\n{size: M, estimates: {}}\n---\n", estimates={"tasks": {}})


def test_unreadable_front_matter_is_an_error() -> None:
    with pytest.raises(ValueError):
        estimates.parse("---\ntags: [\n---\n")
    with pytest.raises(ValueError, match="'actual' must be a mapping"):
        estimates.parse("---\nactual: soon\n---\n")


GOOD_TAGS = {"area": ["cli"], "kind": ["new-command"]}


@pytest.mark.parametrize(
    ("tags", "size", "expected"),
    [
        (GOOD_TAGS, "M", []),
        (None, None, ["tags are missing", "size is missing"]),
        ({"area": ["cli"]}, "M", ["tags.kind is missing"]),
        ({**GOOD_TAGS, "mood": ["happy"]}, "M", ["unknown tag dimension 'mood'"]),
        ({**GOOD_TAGS, "language": ["Python 3"]}, "M", ["tags.language: 'Python 3'"]),
        ({**GOOD_TAGS, "language": "python"}, "M", ["tags.language must be a list"]),
        (["cli"], "M", ["tags must map"]),
        (GOOD_TAGS, "HUGE", ["size 'HUGE'"]),
    ],
)
def test_problems_name_what_to_fix(tags: object, size: object, expected: list[str]) -> None:
    found = estimates.problems(estimates.EstimateDoc(tags=tags, size=size))

    assert len(found) == len(expected)
    assert all(message.startswith(start) for message, start in zip(found, expected)), found


def test_size_range_defaults_and_overrides() -> None:
    assert estimates.size_range("M", None) == [4, 12]
    assert estimates.size_range("M", {"M": [2, 3.5]}) == [2, 3.5]
    assert estimates.size_range("L", {"M": [2, 3]}) == [12, 36]


@pytest.mark.parametrize("bad", [[4], [5, 4], [0, 4], ["1", "2"], [True, 4], "4-12"])
def test_a_bad_configured_range_is_named(bad: object) -> None:
    with pytest.raises(ValueError, match=r"\[estimate\] M"):
        estimates.size_range("M", {"M": bad})


def test_estimate_must_be_a_table() -> None:
    with pytest.raises(ValueError, match="table"):
        estimates.size_range("M", [1, 2])
