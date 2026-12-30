"""What the verdict says about rules nothing checks, and the handoff rule kind."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import init_git_repo, stage

from gauntlet.gates import evaluate_rule
from gauntlet.rules import RuleDefinition
from gauntlet.verdict import format_human, format_json, run_verdict, verdict_passed

REPO_ROOT = Path(__file__).resolve().parent.parent


def _write(root: Path, path: str, text: str) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    stage(root, target)


def _handoff(root: Path) -> tuple[bool | None, str]:
    return evaluate_rule(root, RuleDefinition("GR-h", "d", "handoff_log_required"), "staged")


@pytest.mark.parametrize("strictness", ["soft", "hard"])
def test_unknown_kind_is_guidance_and_never_blocks(tmp_path: Path, strictness: str) -> None:
    init_git_repo(tmp_path)
    _write(
        tmp_path,
        "themis/rules/GR-advice.yaml",
        f"id: GR-advice\ndescription: d\nkind: be_nice\ndefault_strictness: {strictness}\n",
    )
    results = run_verdict(tmp_path, "precommit")
    assert verdict_passed(results)
    assert f"[GUIDE] ({strictness}) GR-advice: no automated checker" in format_human(results)
    entry = next(r for r in json.loads(format_json(results))["results"] if r["id"] == "GR-advice")
    assert entry == {
        "id": "GR-advice",
        "passed": True,
        "strictness": strictness,
        "blocking": False,
        "evaluated": False,
        "message": "no automated checker for rule kind 'be_nice'",
    }


def test_checked_results_are_marked_evaluated(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    results = {r.id: r for r in run_verdict(tmp_path, "precommit")}
    assert results["secret-scan"].evaluated is True
    assert "[PASS] (hard) secret-scan" in format_human(list(results.values()))


def test_checking_a_task_needs_that_features_progress(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _write(tmp_path, "specs/shop/tasks.md", "- [x] A\n- [ ] B\n")
    passed, message = _handoff(tmp_path)
    assert passed is False
    assert "specs/shop/progress.md" in message

    _write(tmp_path, "specs/other/progress.md", "x\n")
    assert _handoff(tmp_path)[0] is False

    _write(tmp_path, "specs/shop/progress.md", "x\n")
    assert _handoff(tmp_path)[0] is True


def test_editing_tasks_without_checking_one_needs_nothing(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    _write(tmp_path, "specs/shop/tasks.md", "- [ ] A, whose text mentions `- [x]`\n")
    assert _handoff(tmp_path) == (True, "no task was checked off")


def test_only_the_known_guidance_rules_are_unchecked_here() -> None:
    guide = {r.id for r in run_verdict(REPO_ROOT, "precommit") if r.id.startswith("GR-") and not r.evaluated}
    assert guide == {
        "GR-artifact-language",
        "GR-commit-per-flow",
        "GR-estimate-recorded",
        "GR-mvp-sized-tasks",
        "GR-no-quality-drift",
        "GR-ownership-boundary",
        "GR-sensor-verified-done",
        "GR-toth-consult",
        "GR-verify-before-done",
    }
