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
