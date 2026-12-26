"""What a feature took: the `actual` block written at `done`."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from conftest import init_git_repo
from typer.testing import CliRunner

from gauntlet import cli, estimates, estimating
from gauntlet.cli import app

runner = CliRunner()


def _run(root: Path, *args: str, code: int = 0) -> str:
    result = runner.invoke(app, [*args, "--path", str(root)])
    assert result.exit_code == code, result.output
    return result.output


def _commit(root: Path, files: dict[str, str], date: str = "2026-01-01T00:00:00Z") -> None:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "x", "--date", date], cwd=root, check=True)


def _state(phase: str, approved: tuple[str, ...] = (), times: dict | None = None, **feature: str) -> str:
    artifacts = {p: {"hash": "h", "approved": p in approved} for p in ("specify", "refined", "planned", "tasks")}
    for name, at in (times or {}).items():
        artifacts[name]["approved_at"] = at
    shop = {"phase": phase, "artifacts": artifacts, "modules": [], **feature}
    return json.dumps({"charter": None, "features": {"shop": shop}})


ALL = ("refined", "planned", "tasks")
TIMED = _state(
    "done",
    ALL,
    {"refined": "2026-01-01T01:00:00Z", "planned": "2026-01-01T03:00:00Z", "tasks": "2026-01-01T03:30:00Z"},
    started_at="2026-01-01T00:00:00Z",
    done_at="2026-01-01T10:00:00Z",
)


def _actual(root: Path) -> dict:
    return estimates.parse((root / "specs/shop/estimate.md").read_text(encoding="utf-8")).actual


def test_times_from_state(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    estimate = "---\ntags: {area: [cli]}\nestimates:\n  specify: {lead_time_hours: [4, 12]}\n---\n\nProse.\n"
    cost = (
        "| Phase | Started | Finished | Duration | Tokens |\n|---|---|---|---|---|\n"
        "| specify | 2026-01-01T00:00:00Z | 2026-01-01T00:02:30Z | 9m | — |\n"
        "| plan | — | 2026-01-01T00:10:00Z | 1h 5m | — |\n| tasks | — | — | — | — |\n"
    )
    _commit(tmp_path, {"core/state.json": TIMED, "specs/shop/estimate.md": estimate, "specs/shop/cost.md": cost})

    output = _run(tmp_path, "estimate", "--actual", "shop")

    assert "'shop' took 10h (from state; ×1.25 of the specify estimate)" in output
    assert _actual(tmp_path) == {
        "lead_time_hours": 10.0,
        "phase_hours": {"specify": 1.0, "planned": 2.0, "tasks": 0.5, "implement": 6.5},
        "agent_minutes": 68,
        "ratio": {"specify": 1.25},
        "source": "state",
        "at": "2026-01-01T10:00:00Z",
    }
    assert (tmp_path / "specs/shop/estimate.md").read_text(encoding="utf-8").endswith("---\n\nProse.\n")


def test_missing_times_come_from_git(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _commit(tmp_path, {"specs/shop/spec.md": "a", "core/state.json": _state("specify")}, "2026-02-01T00:00:00Z")
    _commit(tmp_path, {"core/state.json": _state("planned", ("refined",))}, "2026-02-01T01:00:00Z")
    _commit(tmp_path, {"core/state.json": _state("refined")}, "2026-02-01T02:00:00Z")  # approval dropped
    _commit(tmp_path, {"core/state.json": _state("tasks", ("refined", "planned"))}, "2026-02-01T05:00:00+02:00")
    _commit(tmp_path, {"core/state.json": _state("implement", ALL)}, "2026-02-01T04:00:00Z")
    _commit(tmp_path, {"core/state.json": _state("done", ALL)}, "2026-02-01T09:00:00Z")

    _run(tmp_path, "estimate", "--actual", "shop")

    actual = _actual(tmp_path)
    assert actual["lead_time_hours"] == 9.0
    assert actual["phase_hours"] == {"specify": 3.0, "planned": 0.0, "tasks": 1.0, "implement": 5.0}
    assert (actual["source"], actual["at"]) == ("git", "2026-02-01T09:00:00Z")


def test_a_start_missing_from_state_comes_from_git(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    data = json.loads(TIMED)
    del data["features"]["shop"]["started_at"]
    _commit(tmp_path, {"specs/shop/spec.md": "a"}, "2025-12-31T22:00:00Z")
    _commit(tmp_path, {"core/state.json": json.dumps(data)})

    _run(tmp_path, "estimate", "--actual", "shop")

    assert _actual(tmp_path)["lead_time_hours"] == 12.0
    assert _actual(tmp_path)["source"] == "git"


def test_changes_are_those_of_the_commits_that_checked_a_box(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    flow = "---\nmodule: billing\nflow: pay\ncovers: ['src/pay*.py']\n---\n# Flow: Pay\n"
    _commit(tmp_path, {"toth/billing/pay.md": flow, "unrelated.py": "x\n", "core/state.json": TIMED})
    _commit(tmp_path, {"specs/shop/tasks.md": "- [ ] A\n", "core/state.json": TIMED + "\n"})
    _commit(tmp_path, {"specs/shop/tasks.md": "- [x] A\n", "src/pay.py": "a\nb\n", "src/app/ui/btn.ts": "a\n"})
    _commit(tmp_path, {"src/forgot_the_box.py": "x\n"})
    _commit(tmp_path, {"specs/shop/tasks.md": "- [x] A\n- [x] B\n", "src/pay.py": "a\n", "Makefile": "x\n"})

    _run(tmp_path, "estimate", "--actual", "shop")

    actual = _actual(tmp_path)
    assert actual["files_changed"] == 3
    assert actual["lines_changed"] == 2 + 1 + 1 + 1  # pay.py added, btn.ts, pay.py line removed, Makefile
    assert actual["languages"] == ["python", "typescript"]
    assert actual["areas"] == ["billing", "root", "src/app"]


def test_refused_unless_done(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _commit(tmp_path, {"core/state.json": _state("implement", ALL)})

    assert "'shop' is not done yet" in _run(tmp_path, "estimate", "--actual", "shop", code=1)
    assert not (tmp_path / "specs/shop/estimate.md").exists()


def _to_implement(root: Path) -> None:
    init_git_repo(root)
    _run(root, "specify", "shop", "A shop")
    for name, command in (("spec.md", "refined"), ("plan.md", "planned"), ("tasks.md", "approve")):
        (root / "specs/shop" / name).write_text("- [x] **A — all.**\n", encoding="utf-8")
        _run(root, command, "shop")
    _commit(root, {"app.py": "x = 1\n"})


def test_done_writes_the_actual_and_asks_for_key_points(tmp_path: Path) -> None:
    _to_implement(tmp_path)

    output = _run(tmp_path, "done", "shop")

    assert "'shop' took 0h (from state)" in output
    assert "Write its key points in specs/shop/estimate.md" in output
    assert _actual(tmp_path)["files_changed"] == 1
    assert (tmp_path / "specs/shop/estimate.md").read_text(encoding="utf-8").endswith("## Key points\n")


@pytest.mark.parametrize("failure", ["raises", "unreadable"])
def test_done_succeeds_when_the_actual_cannot_be_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    _to_implement(tmp_path)
    if failure == "raises":
        monkeypatch.setattr(cli, "write_actual", lambda root, feature_id: 1 / 0)
    else:
        (tmp_path / "specs/shop/estimate.md").write_text("---\ntags: [\n---\n", encoding="utf-8")

    output = _run(tmp_path, "done", "shop")

    assert "warning: what 'shop' took was not recorded" in output
    assert "gauntlet estimate --actual shop" in output
    assert estimating.ProjectState.load(tmp_path).features["shop"].phase == "done"


def test_backfill_gives_each_feature_its_own_times_and_keeps_existing_ones(tmp_path: Path) -> None:
    def state(shop: str, cart: str) -> str:
        features = {
            name: {"phase": phase, "artifacts": {"tasks": {"hash": "h", "approved": phase != "specify"}}, "modules": []}
            for name, phase in (("shop", shop), ("cart", cart), ("old", "done"), ("open", "implement"))
        }
        return json.dumps({"charter": None, "features": features})

    init_git_repo(tmp_path)
    kept = "---\nactual: {lead_time_hours: 99}\n---\n"
    _commit(
        tmp_path,
        {"specs/shop/spec.md": "a", "specs/old/estimate.md": kept, "core/state.json": state("specify", "specify")},
        "2026-03-01T00:00:00Z",
    )
    _commit(tmp_path, {"specs/cart/spec.md": "a"}, "2026-03-01T01:00:00Z")
    _commit(tmp_path, {"core/state.json": state("implement", "implement")}, "2026-03-01T02:00:00Z")  # both at once
    _commit(tmp_path, {"core/state.json": state("done", "implement")}, "2026-03-01T05:00:00Z")
    _commit(tmp_path, {"core/state.json": state("done", "done")}, "2026-03-01T09:00:00Z")

    output = _run(tmp_path, "estimate", "--backfill")

    assert "'shop' took 5h (from git)" in output
    assert "'cart' took 8h (from git)" in output
    assert _actual(tmp_path)["phase_hours"] == {"implement": 3.0}
    assert (tmp_path / "specs/old/estimate.md").read_text(encoding="utf-8") == kept
    assert not (tmp_path / "specs/open").exists()
    assert "No done feature is missing" in _run(tmp_path, "estimate", "--backfill")


def test_backfill_warns_on_a_feature_it_cannot_measure(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    (tmp_path / "core").mkdir()
    (tmp_path / "core/state.json").write_text(_state("done", ALL), encoding="utf-8")  # never committed

    assert "warning: shop skipped: cannot tell" in _run(tmp_path, "estimate", "--backfill")


def test_a_spec_committed_late_starts_when_cost_md_says(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    cost = "| specify | 2026-04-01T00:00:00Z | 2026-04-01T00:01:00Z | 1m | — |\n| plan | — | — | — | — |\n"
    files = {"specs/shop/spec.md": "a", "specs/shop/cost.md": cost, "core/state.json": _state("done", ALL)}
    _commit(tmp_path, files, "2026-04-01T20:00:00Z")

    _run(tmp_path, "estimate", "--actual", "shop")

    assert _actual(tmp_path)["lead_time_hours"] == 20.0
