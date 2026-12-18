from __future__ import annotations

import subprocess
from pathlib import Path

from conftest import init_git_repo, stage

from gauntlet import toth
from gauntlet.flows import run_toth_index
from gauntlet.gates import evaluate_rule
from gauntlet.rules import RuleDefinition
from gauntlet.verdict import run_verdict


def _rule(kind: str) -> RuleDefinition:
    return RuleDefinition(id=f"GR-{kind}", description="", kind=kind, default_strictness="soft", params={})


FLOW = """---
module: app
flow: sync
covers: ["src/app/*.py"]
verified_at: abc123
tests: []
---
# Flow: Sync

1. `src/app/sync.py::push_issue`
"""


def _project(root: Path) -> None:
    init_git_repo(root)
    (root / "src" / "app").mkdir(parents=True)
    (root / "src" / "app" / "sync.py").write_text("def push_issue():\n    pass\n", encoding="utf-8")
    (root / "toth" / "app").mkdir(parents=True)
    (root / "toth" / "app" / "sync.md").write_text(FLOW, encoding="utf-8")
    (root / "toth" / "README.md").write_text(
        f"# Toth\n\n{toth.INDEX_START}\n{toth.INDEX_END}\n", encoding="utf-8"
    )
    run_toth_index(root)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "project"], cwd=root, check=True)


# --- toth_freshness ----------------------------------------------------------


def test_freshness_warns_when_covered_file_changes_alone(tmp_path: Path) -> None:
    _project(tmp_path)
    (tmp_path / "src" / "app" / "sync.py").write_text("def push_issue():\n    return 1\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "src" / "app" / "sync.py")

    passed, message = evaluate_rule(tmp_path, _rule("toth_freshness"), "staged")

    assert passed is False
    assert "toth/app/sync.md covers src/app/sync.py, changed without it" in message


def test_freshness_passes_when_document_changes_too(tmp_path: Path) -> None:
    _project(tmp_path)
    (tmp_path / "src" / "app" / "sync.py").write_text("def push_issue():\n    return 1\n", encoding="utf-8")
    doc = tmp_path / "toth" / "app" / "sync.md"
    doc.write_text(FLOW.replace("abc123", "def456"), encoding="utf-8")
    stage(tmp_path, tmp_path / "src" / "app" / "sync.py")
    stage(tmp_path, doc)

    passed, _ = evaluate_rule(tmp_path, _rule("toth_freshness"), "staged")

    assert passed is True


def test_freshness_ignores_uncovered_files(tmp_path: Path) -> None:
    _project(tmp_path)
    (tmp_path / "other.py").write_text("x = 1\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "other.py")

    assert evaluate_rule(tmp_path, _rule("toth_freshness"), "staged")[0] is True


# --- toth_references ---------------------------------------------------------


def test_references_fail_on_renamed_symbol_then_pass_when_fixed(tmp_path: Path) -> None:
    _project(tmp_path)
    (tmp_path / "src" / "app" / "sync.py").write_text("def publish_issue():\n    pass\n", encoding="utf-8")

    passed, message = evaluate_rule(tmp_path, _rule("toth_references"), "staged")
    assert passed is False
    assert "toth/app/sync.md: `src/app/sync.py::push_issue`: 'push_issue' is not found in src/app/sync.py" in message

    doc = tmp_path / "toth" / "app" / "sync.md"
    doc.write_text(FLOW.replace("push_issue", "publish_issue"), encoding="utf-8")
    passed, message = evaluate_rule(tmp_path, _rule("toth_references"), "staged")
    assert passed is True, message


# --- toth_index --------------------------------------------------------------


def test_index_fails_when_out_of_date_then_passes_after_index(tmp_path: Path) -> None:
    _project(tmp_path)
    assert evaluate_rule(tmp_path, _rule("toth_index"), "staged")[0] is True
    (tmp_path / "toth" / "app" / "push.md").write_text(
        FLOW.replace("flow: sync", "flow: push").replace("# Flow: Sync", "# Flow: Push"), encoding="utf-8"
    )

    passed, message = evaluate_rule(tmp_path, _rule("toth_index"), "staged")
    assert passed is False
    assert "run `gauntlet toth index`" in message

    run_toth_index(tmp_path)
    assert evaluate_rule(tmp_path, _rule("toth_index"), "staged")[0] is True


def test_index_fails_without_readme_or_markers(tmp_path: Path) -> None:
    _project(tmp_path)
    readme = tmp_path / "toth" / "README.md"
    readme.write_text("# Toth\n", encoding="utf-8")
    assert "no single" in evaluate_rule(tmp_path, _rule("toth_index"), "staged")[1]
    readme.unlink()
    assert "is missing" in evaluate_rule(tmp_path, _rule("toth_index"), "staged")[1]


# --- no toth/ ----------------------------------------------------------------


def test_every_kind_passes_without_toth(tmp_path: Path) -> None:
    init_git_repo(tmp_path)
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "app.py")

    for kind in ("toth_freshness", "toth_references", "toth_index"):
        assert evaluate_rule(tmp_path, _rule(kind), "staged") == (True, "no toth/ folder")


# --- shipped rules -----------------------------------------------------------


def test_shipped_rules_are_soft_and_reported_by_the_verdict(tmp_path: Path) -> None:
    _project(tmp_path)
    builtin = tmp_path / "themis" / "rules" / "builtin"
    builtin.mkdir(parents=True)
    scaffold = Path(__file__).parent.parent / "src" / "gauntlet" / "scaffold" / "managed" / "themis" / "rules" / "builtin"
    for name in ("GR-toth-freshness", "GR-toth-references", "GR-toth-index"):
        (builtin / f"{name}.yaml").write_text((scaffold / f"{name}.yaml").read_text(), encoding="utf-8")
    (tmp_path / "src" / "app" / "sync.py").write_text("def push_issue():\n    return 1\n", encoding="utf-8")
    stage(tmp_path, tmp_path / "src" / "app" / "sync.py")

    results = {r.id: r for r in run_verdict(tmp_path, "precommit")}

    assert results["GR-toth-freshness"].passed is False
    assert results["GR-toth-freshness"].strictness == "soft"
    assert results["GR-toth-freshness"].blocking is False
    assert results["GR-toth-references"].passed is True
    assert results["GR-toth-index"].passed is True
