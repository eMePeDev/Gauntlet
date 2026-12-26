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


def _past(name: str, hours: float, tags: dict | None = None, estimate: list | None = None, factor: float = 1.0) -> estimates.Past:
    blocks = {"specify": {"lead_time_hours": estimate, "calibration": factor}} if estimate else {}
    doc = estimates.EstimateDoc(tags=tags or GOOD_TAGS, estimates=blocks, actual={"lead_time_hours": hours})
    return estimates.Past(name, doc)


def test_similarity_weighs_dimensions() -> None:
    base = {"area": ["cli", "issues"], "kind": ["fix"], "language": ["python"]}

    assert estimates.similarity(base, base) == 1.0
    assert estimates.similarity(base, {"area": ["docs"], "kind": ["chore"]}) == 0.0
    # area shares 1 of 2 (weight 3), kind equal (2), language only on one side (1): 3.5 / 6
    assert estimates.similarity(base, {"area": ["cli"], "kind": ["fix"]}) == pytest.approx(3.5 / 6)
    assert estimates.similarity({}, {}) == 0.0


def test_most_similar_drops_strangers_keeps_five_and_prefers_the_newer() -> None:
    history = [_past(f"f{i}", i) for i in range(1, 7)] + [_past("stranger", 99, {"area": ["x"], "kind": ["y"]})]

    assert [s.feature_id for s in estimates.most_similar(GOOD_TAGS, history)] == ["f6", "f5", "f4", "f3", "f2"]


@pytest.mark.parametrize(
    ("hours", "expected"),
    [([1, 2], None), ([5, 1, 3], [1, 5]), ([4, 1, 3, 2], [1.75, 3.25]), ([1, 2, 3, 4, 100], [2, 4])],
)
def test_history_range(hours: list[float], expected: list[float] | None) -> None:
    assert estimates.history_range(hours) == expected


def test_calibration_is_the_median_ratio_of_the_last_ten() -> None:
    old = [_past(f"old{i}", 30, estimate=[5, 15]) for i in range(20)]
    recent = [_past(f"new{i}", hours, estimate=[5, 15]) for i, hours in enumerate([12] * 5 + [14] * 5)]

    assert estimates.calibration(old + recent) == 1.3


def test_calibration_limits_and_too_little_history() -> None:
    assert estimates.calibration([_past("a", 50, estimate=[5, 15])] * 2 + [_past("no-estimate", 9)]) == 1.0
    assert estimates.calibration([_past("a", 100, estimate=[5, 15])] * 3) == 3.0
    assert estimates.calibration([_past("a", 1, estimate=[5, 15])] * 3) == 0.5


def test_a_calibration_that_works_does_not_undo_itself() -> None:
    # Raw estimates of 10h that take 20h, already corrected by ×2 to 20h.
    assert estimates.calibration([_past("a", 20, estimate=[10, 30], factor=2.0)] * 3) == 2.0


def test_the_tasks_estimate_is_the_one_judged() -> None:
    specify, tasks = {"lead_time_hours": [1, 2]}, {"lead_time_hours": [3, 4]}

    assert estimates.final_estimate(estimates.EstimateDoc(estimates={"specify": specify, "tasks": tasks})) == tasks
    assert estimates.final_estimate(estimates.EstimateDoc(estimates={"specify": specify, "tasks": "?"})) == specify
    assert estimates.final_estimate(estimates.EstimateDoc()) is None


def test_trend_compares_the_last_five_with_those_before() -> None:
    # Estimated 5–15h (midpoint 10). Earlier ones take 40h (75% off, outside), later ones 12.5h (20% off, inside).
    history = [_past(f"early{i}", 40, estimate=[5, 15]) for i in range(2)]
    history += [_past("no-estimate", 3)]
    history += [_past(f"late{i}", 12.5, estimate=[5, 15]) for i in range(5)]

    last, before = estimates.trend(history)

    assert last == estimates.Accuracy(count=5, median_error=20.0, hit_rate=100.0)
    assert before == estimates.Accuracy(count=2, median_error=75.0, hit_rate=0.0)


def test_no_trend_with_fewer_than_six() -> None:
    assert estimates.trend([_past(f"f{i}", 10, estimate=[5, 15]) for i in range(5)] + [_past("x", 1)]) is None
