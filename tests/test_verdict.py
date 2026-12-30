from __future__ import annotations

from pathlib import Path

from conftest import init_git_repo, stage

from gauntlet.verdict import format_human, format_json, run_verdict, verdict_passed


def test_run_verdict_all_pass_on_clean_repo(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    (tmp_path / "notes.md").write_text("hello\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "notes.md")

    results = run_verdict(tmp_path, "precommit")

    assert verdict_passed(results) is True
    ids = {r.id for r in results}
    assert ids == {
        "phase-order",
        "approved-documents",
        "clarifications-resolved",
        "task-diff-sync",
        "constitution-compliance",
        "secret-scan",
        "project-checks",
    }
    assert "Verdict: PASS" in format_human(results)
    assert '"verdict": "pass"' in format_json(results)


def test_run_verdict_blocks_on_secret(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    # Split so this repo's own secret-scan gate doesn't flag the fixture itself.
    fake_aws_key = "AKIA" + "ABCDEFGHIJKLMNOP"
    (tmp_path / "app.py").write_text(f"KEY = '{fake_aws_key}'\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")

    results = run_verdict(tmp_path, "precommit")

    assert verdict_passed(results) is False
    assert "Verdict: FAIL" in format_human(results)
    assert '"verdict": "fail"' in format_json(results)


def test_run_verdict_evaluates_project_rule_pack(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    rules_dir = tmp_path / "themis" / "rules"
    rules_dir.mkdir(parents=True)
    (rules_dir / "GR-tiny-diffs.yaml").write_text(
        "id: GR-tiny-diffs\n"
        "description: keep diffs small\n"
        "kind: diff_size_limit\n"
        "default_strictness: hard\n"
        "params:\n"
        "  max_changed_lines: 1\n",
        encoding="utf-8",
    )
    big_file = tmp_path / "app.py"
    big_file.write_text("\n".join(f"line {i}" for i in range(10)) + "\n", encoding="utf-8")
    stage(tmp_path, big_file)

    feature_dir = tmp_path / "specs" / "demo"
    feature_dir.mkdir(parents=True)
    (feature_dir / "tasks.md").write_text("- [x] done\n", encoding="utf-8")
    core_dir = tmp_path / "core"
    core_dir.mkdir()
    (core_dir / "state.json").write_text(
        '{"charter": null, "features": {"demo": {"phase": "implement", '
        '"artifacts": {"tasks": {"hash": "x", "approved": true}}, "modules": []}}}',
        encoding="utf-8",
    )

    results = run_verdict(tmp_path, "precommit")

    rule_result = next(r for r in results if r.id == "GR-tiny-diffs")
    assert rule_result.passed is False
    assert rule_result.blocking is True
    assert verdict_passed(results) is False
