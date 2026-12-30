"""When each phase happened: the optional timestamps in core/state.json."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from conftest import init_git_repo
from typer.testing import CliRunner

from gauntlet import phases
from gauntlet import state as state_module
from gauntlet.cli import app
from gauntlet.state import ProjectState, utc_now

runner = CliRunner()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Replaces the clock: `clock[0] = "t2"` sets what every command records from then on."""
    now = ["t0"]
    monkeypatch.setattr(state_module, "utc_now", lambda: now[0])
    monkeypatch.setattr(phases, "utc_now", lambda: now[0])
    return now


def _run(root: Path, *args: str) -> None:
    result = runner.invoke(app, [*args, "--path", str(root)])
    assert result.exit_code == 0, result.output


def _write(root: Path, name: str, text: str) -> None:
    (root / "specs/shop" / name).write_text(text, encoding="utf-8")


def _feature(root: Path) -> dict:
    return json.loads((root / "core/state.json").read_text(encoding="utf-8"))["features"]["shop"]


def _times(root: Path, phase: str) -> tuple[str | None, str | None]:
    artifact = _feature(root)["artifacts"][phase]
    return artifact.get("generated_at"), artifact.get("approved_at")


def _to_done(root: Path, clock: list[str]) -> None:
    init_git_repo(root)
    clock[0] = "t1"
    _run(root, "specify", "shop", "A shop")
    _write(root, "spec.md", "# Spec\n")
    clock[0] = "t2"
    _run(root, "refined", "shop")
    _write(root, "plan.md", "# Plan\n")
    clock[0] = "t3"
    _run(root, "planned", "shop")
    _write(root, "tasks.md", "- [x] **A — all.**\n")
    clock[0] = "t4"
    _run(root, "approve", "shop")
    clock[0] = "t5"
    _run(root, "done", "shop")


def test_utc_now_is_iso_8601_to_the_second() -> None:
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", utc_now())


def test_each_command_records_its_time(tmp_path: Path, clock: list[str]) -> None:
    _to_done(tmp_path, clock)

    feature = _feature(tmp_path)
    assert feature["started_at"] == "t1"
    assert _times(tmp_path, "specify") == ("t1", None)
    assert _times(tmp_path, "refined") == ("t2", "t2")
    assert _times(tmp_path, "planned") == ("t2", "t3")
    assert _times(tmp_path, "tasks") == ("t3", "t4")
    assert feature["done_at"] == "t5"


def test_specify_again_keeps_the_start(tmp_path: Path, clock: list[str]) -> None:
    _run(tmp_path, "specify", "shop", "A shop")
    clock[0] = "t9"
    _run(tmp_path, "specify", "shop", "A better shop")

    assert _feature(tmp_path)["started_at"] == "t0"
    assert _times(tmp_path, "specify") == ("t9", None)


def test_refine_again_drops_the_approval_and_its_time(tmp_path: Path, clock: list[str]) -> None:
    _run(tmp_path, "specify", "shop", "A shop")
    _write(tmp_path, "spec.md", "# Spec\n")
    _run(tmp_path, "refined", "shop")
    clock[0] = "t9"
    _run(tmp_path, "refine", "shop")

    assert _feature(tmp_path)["artifacts"]["refined"]["approved"] is False
    assert _times(tmp_path, "refined") == ("t9", None)


@pytest.mark.parametrize("reopen", [["implement", "shop"], ["specify", "shop", "Again"]])
def test_reopening_clears_done_at(tmp_path: Path, clock: list[str], reopen: list[str]) -> None:
    _to_done(tmp_path, clock)

    _run(tmp_path, *reopen)

    assert "done_at" not in _feature(tmp_path)


def test_done_after_reopening_records_the_new_time(tmp_path: Path, clock: list[str]) -> None:
    _to_done(tmp_path, clock)
    _run(tmp_path, "implement", "shop")
    clock[0] = "t9"
    _run(tmp_path, "done", "shop")

    assert _feature(tmp_path)["done_at"] == "t9"
    assert _feature(tmp_path)["started_at"] == "t1"


OLD_STATE = """{
  "charter": null,
  "features": {
    "shop": {
      "phase": "tasks",
      "artifacts": {
        "specify": {
          "hash": "aa",
          "approved": false
        },
        "tasks": {
          "hash": "bb",
          "approved": false
        }
      },
      "modules": []
    }
  }
}
"""


def test_state_without_timestamps_round_trips_byte_identical(tmp_path: Path) -> None:
    path = tmp_path / "core/state.json"
    path.parent.mkdir()
    path.write_text(OLD_STATE, encoding="utf-8")

    ProjectState.load(tmp_path).save()

    assert path.read_text(encoding="utf-8") == OLD_STATE


def test_an_older_feature_never_gets_a_wrong_start(tmp_path: Path, clock: list[str]) -> None:
    path = tmp_path / "core/state.json"
    path.parent.mkdir()
    path.write_text(OLD_STATE, encoding="utf-8")
    (tmp_path / "specs/shop").mkdir(parents=True)
    (tmp_path / "specs/shop/tasks.md").write_text("- [ ] A\n", encoding="utf-8")

    _run(tmp_path, "approve", "shop")
    _run(tmp_path, "specify", "shop", "Again")

    assert "started_at" not in _feature(tmp_path)
    assert _times(tmp_path, "tasks") == (None, "t0")
