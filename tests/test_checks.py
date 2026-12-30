"""The project's own checks: `[checks]`, the runner and the `project-checks` gate."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import init_git_repo
from typer.testing import CliRunner

from gauntlet import checks
from gauntlet.checks import run_check
from gauntlet.cli import app
from gauntlet.config import GauntletConfig
from gauntlet.gates import gate_project_checks
from gauntlet.state import ProjectState
from gauntlet.verdict import run_verdict

REPO_ROOT = Path(__file__).resolve().parent.parent
PY = f'"{sys.executable}"'


@pytest.fixture(autouse=True)
def _outside_any_check(monkeypatch) -> None:
    """This suite is itself run as a check; its projects are not."""
    monkeypatch.delenv(checks.ROOTS_ENV, raising=False)


def _py(code: str) -> str:
    return f'{PY} -c "{code}"'


def _gate(root: Path, declared: dict | None, mode: str = "range", limit: object = None):
    GauntletConfig(checks=declared, check_timeout_seconds=limit).save(root)
    return gate_project_checks(root, ProjectState(root=root), mode)


# --- the runner ---------------------------------------------------------------


def test_passing_check(tmp_path: Path) -> None:
    result = run_check("ok", _py("print('fine')"), tmp_path, 30)
    assert result.passed and result.exit_code == 0


def test_failing_check_keeps_only_the_last_lines(tmp_path: Path) -> None:
    code = "import sys; [print('line', i, flush=True) for i in range(50)]; print('oops', file=sys.stderr, flush=True); sys.exit(3)"
    result = run_check("bad", _py(code), tmp_path, 30)
    assert (result.passed, result.exit_code, result.problem) == (False, 3, "exit code 3")
    lines = result.output.splitlines()
    assert len(lines) == checks.OUTPUT_LINES
    assert "oops" in lines and "line 49" in lines and "line 5" not in lines


def test_unknown_command_fails(tmp_path: Path) -> None:
    assert not run_check("typo", "no-such-command-here", tmp_path, 30).passed


def test_command_that_cannot_start_fails(tmp_path: Path) -> None:
    result = run_check("nowhere", "true", tmp_path / "missing", 30)
    assert result.exit_code is None and result.problem.startswith("could not start")


@pytest.mark.skipif(os.name == "nt", reason="POSIX shell syntax")
def test_time_limit_ends_the_child_processes_too(tmp_path: Path) -> None:
    started = time.monotonic()
    result = run_check("slow", "(sleep 2; touch survived) & sleep 30", tmp_path, 0.5)
    assert result.problem == "exceeded the limit of 0.5s"
    assert time.monotonic() - started < 10
    time.sleep(2.2)
    assert not (tmp_path / "survived").exists()


def test_git_repository_variables_are_removed(tmp_path: Path, monkeypatch) -> None:
    listed = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, check=True)
    assert set(listed.stdout.split()) <= set(checks.GIT_LOCAL_ENV)
    monkeypatch.setenv("GIT_DIR", "/somewhere/.git")
    monkeypatch.setenv("KEPT", "yes")
    result = run_check("env", _py("import os; print(os.environ.get('GIT_DIR'), os.environ.get('KEPT'))"), tmp_path, 30)
    assert result.output == "None yes"


# --- the gate -----------------------------------------------------------------


def test_nothing_declared_is_guidance(tmp_path: Path) -> None:
    for declared in (None, {}):
        passed, message = _gate(tmp_path, declared)
        assert passed is None and "no checks declared" in message


def test_nothing_runs_at_precommit(tmp_path: Path) -> None:
    passed, message = _gate(tmp_path, {"tests": _py("open('ran', 'w')")}, "staged")
    assert passed is None and "tests" in message
    assert not (tmp_path / "ran").exists()


def test_every_failure_is_reported_together(tmp_path: Path) -> None:
    declared = {
        "lint": _py("print('bad style'); raise SystemExit(1)"),
        "types": _py("print('ok')"),
        "tests": _py("print('1 failed'); raise SystemExit(2)"),
    }
    passed, message = _gate(tmp_path, declared)
    assert passed is False
    assert "2 of 3 check(s) failed" in message
    assert "lint: exit code 1\n    bad style" in message
    assert "tests: exit code 2\n    1 failed" in message


def test_uncommitted_changes_are_named(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    assert "uncommitted changes" in _gate(tmp_path, {"ok": _py("pass")})[1]
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "all in"], cwd=tmp_path, check=True)
    assert _gate(tmp_path, {"ok": _py("pass")}) == (True, "passed: ok")


@pytest.mark.parametrize("mode", ["staged", "range"])
@pytest.mark.parametrize("value", ["", "  ", 3, ["pytest"]])
def test_malformed_check_names_its_key(tmp_path: Path, value: object, mode: str) -> None:
    passed, message = _gate(tmp_path, {"tests": value}, mode)
    assert passed is False and "[checks] tests" in message


@pytest.mark.parametrize("limit", [0, -1, "10", True])
def test_malformed_limit_names_its_key(tmp_path: Path, limit: object) -> None:
    passed, message = _gate(tmp_path, {"tests": _py("pass")}, limit=limit)
    assert passed is False and "check_timeout_seconds" in message


def test_limit_from_the_configuration_applies(tmp_path: Path) -> None:
    passed, message = _gate(tmp_path, {"slow": _py("import time; time.sleep(30)")}, limit=0.5)
    assert passed is False and "exceeded the limit of 0.5s" in message


def test_a_check_that_runs_its_own_verdict_fails_instead_of_looping(tmp_path: Path, monkeypatch) -> None:
    init_git_repo(tmp_path)
    monkeypatch.setenv("PYTHONPATH", str(REPO_ROOT / "src"))
    command = f'{PY} -c "from gauntlet.cli import app; app()" verdict --stage ci --path .'
    started = time.monotonic()
    passed, message = _gate(tmp_path, {"loop": command})
    assert passed is False
    assert "own verdict" in message
    assert time.monotonic() - started < 30


def test_done_shows_the_failed_output(tmp_path: Path) -> None:
    from test_done import TASKS_ALL_DONE, _feature_in_implement, _state_bytes

    _feature_in_implement(tmp_path, TASKS_ALL_DONE)
    GauntletConfig(checks={"tests": _py("print('boom here'); raise SystemExit(1)")}).save(tmp_path)
    before = _state_bytes(tmp_path)
    result = CliRunner().invoke(app, ["done", "shop", "--path", str(tmp_path)])
    assert result.exit_code == 1
    assert "project-checks" in result.output and "boom here" in result.output
    assert _state_bytes(tmp_path) == before


# --- the configuration --------------------------------------------------------


def test_checks_round_trip_and_stay_absent_by_default(tmp_path: Path) -> None:
    GauntletConfig(checks={"tests": "pytest -q"}, check_timeout_seconds=30).save(tmp_path)
    loaded = GauntletConfig.load(tmp_path)
    assert (loaded.checks, loaded.check_timeout_seconds) == ({"tests": "pytest -q"}, 30)

    GauntletConfig().save(tmp_path)
    text = (tmp_path / "themis.toml").read_text(encoding="utf-8")
    assert "[checks]" not in text and "[verdict]" not in text


def test_a_fresh_project_declares_nothing(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    assert CliRunner().invoke(app, ["init", "--no-deps", "--path", str(tmp_path)]).exit_code == 0
    result = next(r for r in run_verdict(tmp_path, "ci") if r.id == "project-checks")
    assert (result.passed, result.evaluated) == (True, False)
