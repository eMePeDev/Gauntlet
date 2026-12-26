"""`gauntlet estimate` on real project folders."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from gauntlet import estimates
from gauntlet.cli import app
from gauntlet.state import ProjectState

runner = CliRunner()

TAGGED = "---\ntags:\n  area: [cli]\n  kind: [new-command]\n  language: [python]\nsize: M\n---\n\n## Key points\n\n- Mine.\n"


def _run(root: Path, *args: str, code: int = 0) -> str:
    result = runner.invoke(app, [*args, "--path", str(root)])
    assert result.exit_code == code, result.output
    return result.output


def _doc(root: Path, feature_id: str = "shop") -> estimates.EstimateDoc:
    return estimates.parse((root / "specs" / feature_id / "estimate.md").read_text(encoding="utf-8"))


@pytest.fixture
def shop(tmp_path: Path) -> Path:
    """A project with feature `shop` specified and tagged, size M."""
    _run(tmp_path, "specify", "shop", "A shop")
    (tmp_path / "specs/shop/estimate.md").write_text(TAGGED, encoding="utf-8")
    return tmp_path


def test_cold_start_uses_the_size_default(shop: Path) -> None:
    output = _run(shop, "estimate", "shop")

    assert "lead time 4h–12h (basis: size M default, no history; calibration ×1)" in output
    doc = _doc(shop)
    assert doc.estimates["specify"]["lead_time_hours"] == [4, 12]
    assert list(doc.estimates) == ["specify"]
    assert (shop / "specs/shop/estimate.md").read_text(encoding="utf-8").endswith("## Key points\n\n- Mine.\n")


def test_configured_sizes_win(shop: Path) -> None:
    (shop / "themis.toml").write_text("[estimate]\nM = [2, 3]\n", encoding="utf-8")

    _run(shop, "estimate", "shop")

    assert _doc(shop).estimates["specify"]["lead_time_hours"] == [2, 3]


def test_after_tasks_the_specify_block_stays(shop: Path) -> None:
    _run(shop, "estimate", "shop")
    before = _doc(shop).estimates["specify"]
    ProjectState.load(shop).record_artifact("shop", "tasks", "- [ ] a")
    path = shop / "specs/shop/estimate.md"
    path.write_text(path.read_text(encoding="utf-8").replace("size: M", "size: L"), encoding="utf-8")

    _run(shop, "estimate", "shop")

    assert _doc(shop).estimates["specify"] == before
    assert _doc(shop).estimates["tasks"]["lead_time_hours"] == [12, 36]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (None, "estimate.md is missing"),
        ("---\nsize: M\n---\n", "tags are missing"),
        ("---\ntags: {area: [cli], kind: [fix]}\n---\n", "size is missing"),
        ("---\ntags: [\n---\n", "not valid YAML"),
    ],
)
def test_refusals_name_the_problem_and_write_nothing(shop: Path, text: str | None, message: str) -> None:
    path = shop / "specs/shop/estimate.md"
    path.unlink() if text is None else path.write_text(text, encoding="utf-8")

    assert message in _run(shop, "estimate", "shop", code=1)

    assert (path.read_text(encoding="utf-8") if path.exists() else None) == text


def test_unknown_and_done_features_are_refused(shop: Path) -> None:
    assert "No feature 'ghost'" in _run(shop, "estimate", "ghost", code=1)
    state = ProjectState.load(shop)
    state.features["shop"].phase = "done"
    state.save()
    assert "'shop' is done" in _run(shop, "estimate", "shop", code=1)


def _finished(root: Path, name: str, hours: float, at: str, estimate: str = "[5, 15]", area: str = "cli") -> None:
    path = root / "specs" / name / "estimate.md"
    path.parent.mkdir(parents=True)
    path.write_text(
        f"---\ntags:\n  area: [{area}]\n  kind: [new-command]\nsize: M\n"
        f"estimates:\n  specify: {{lead_time_hours: {estimate}, calibration: 1.0}}\n"
        f"actual: {{lead_time_hours: {hours}, at: {at}}}\n---\n\n## Key points\n",
        encoding="utf-8",
    )


@pytest.fixture
def history(shop: Path) -> Path:
    for i, hours in enumerate([10, 14, 18, 22], start=1):
        _finished(shop, f"past{i}", hours, f"2026-01-0{i}T00:00:00Z")
    return shop


def test_estimate_from_history(history: Path) -> None:
    output = _run(history, "estimate", "shop")

    # p25–p75 of 10, 14, 18, 22 is 13–19; the median of actual/10 is 1.6
    assert "lead time 20.8h–30.4h (basis: past4, past3, past2, past1; calibration ×1.6)" in output
    assert "past4: similarity 0.83, took 22h" in output
    assert _doc(history).estimates["specify"]["basis"] == ["past4", "past3", "past2", "past1"]


def test_too_few_similar_features_fall_back_to_the_size(shop: Path) -> None:
    _finished(shop, "past1", 10, "2026-01-01T00:00:00Z")

    assert "size M default, only 1 similar feature(s)" in _run(shop, "estimate", "shop")


def test_similar_writes_nothing(history: Path) -> None:
    before = (history / "specs/shop/estimate.md").read_bytes()

    output = _run(history, "estimate", "--similar", "shop")

    assert output.splitlines()[0] == "  past4: similarity 0.83, took 22h"
    assert (history / "specs/shop/estimate.md").read_bytes() == before


def test_tags_counts_every_feature_and_warns_on_a_broken_file(history: Path) -> None:
    _finished(history, "docs-one", 1, "2026-01-09T00:00:00Z", area="docs")
    (history / "specs/past1/estimate.md").write_text("---\ntags: [\n---\n", encoding="utf-8")

    output = _run(history, "estimate", "--tags")

    assert "area: cli (4), docs (1)" in output
    assert "integration: none yet" in output
    assert "specs/past1/estimate.md skipped" in output


@pytest.mark.parametrize("args", [[], ["shop", "--tags"], ["--tags", "--similar", "shop"]])
def test_exactly_one_form(shop: Path, args: list[str]) -> None:
    assert "exactly one of" in _run(shop, "estimate", *args, code=1)


def test_report_lists_in_done_order_and_says_when_history_is_short(history: Path) -> None:
    (history / "specs/past2/estimate.md").write_text(
        "---\nactual: {lead_time_hours: 3, at: 2026-01-02T00:00:00Z}\n---\n", encoding="utf-8"
    )

    lines = _run(history, "estimate", "--report").splitlines()

    assert lines[0] == "past1: took 10h (specify 5h–15h; inside, ×1.00)"
    assert lines[1] == "past2: took 3h (no estimate)"
    assert lines[2] == "past3: took 18h (specify 5h–15h; outside, ×1.80)"
    assert lines[-1].startswith("Trend: not enough history")


def test_report_trend(history: Path) -> None:
    for i in (5, 6):
        _finished(history, f"past{i}", 10, f"2026-01-0{i}T00:00:00Z")

    assert "Trend: last 5: median error 28.6%, inside the range 60%; previous 1: median error 0%" in _run(
        history, "estimate", "--report"
    )


def test_report_without_history(shop: Path) -> None:
    assert "No finished feature" in _run(shop, "estimate", "--report")
