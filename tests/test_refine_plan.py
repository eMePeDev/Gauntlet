from __future__ import annotations

import json
from pathlib import Path

from gauntlet.phases import run_plan, run_refine, run_specify
from gauntlet.state import ProjectState


def test_refine_reports_remaining_markers(tmp_path: Path) -> None:
    run_specify(tmp_path, "checkout", "")

    remaining, spec_path = run_refine(tmp_path, "checkout")

    assert remaining
    assert spec_path == tmp_path / "specs" / "checkout" / "spec.md"
    state = ProjectState.load(tmp_path)
    assert "refined" in state.features["checkout"].artifacts
    assert state.features["checkout"].artifacts["refined"].approved is False


def test_refine_clean_when_markers_resolved(tmp_path: Path) -> None:
    run_specify(tmp_path, "checkout", "desc")
    spec_path = tmp_path / "specs" / "checkout" / "spec.md"
    spec_path.write_text("# Feature Specification: checkout\n\nAll clear.\n", encoding="utf-8")

    remaining, _ = run_refine(tmp_path, "checkout")

    assert remaining == []


def test_plan_requires_refined_approved(tmp_path: Path) -> None:
    state = ProjectState.load(tmp_path)
    ok, reason = state.can_start("checkout", "planned")

    assert ok is False
    assert "gauntlet refined checkout" in reason


def test_plan_allowed_once_refined_approved(tmp_path: Path) -> None:
    run_specify(tmp_path, "checkout", "desc")
    spec_path = tmp_path / "specs" / "checkout" / "spec.md"
    spec_path.write_text("# Feature Specification: checkout\n\nAll clear.\n", encoding="utf-8")
    run_refine(tmp_path, "checkout")
    state = ProjectState.load(tmp_path)
    state.approve("checkout", "refined", spec_path.read_text(encoding="utf-8"))

    ok, _ = ProjectState.load(tmp_path).can_start("checkout", "planned")
    assert ok is True

    out = run_plan(tmp_path, "checkout")
    assert out == tmp_path / "specs" / "checkout" / "plan.md"
    data = json.loads((tmp_path / "core" / "state.json").read_text(encoding="utf-8"))
    assert data["features"]["checkout"]["artifacts"]["planned"]["approved"] is False


def test_plan_template_has_architecture_fit_between_approach_and_affected_areas(tmp_path: Path) -> None:
    from gauntlet.templates import render_plan

    plan = render_plan("checkout")
    headings = [line for line in plan.splitlines() if line.startswith("## ")]
    assert headings == ["## Approach", "## Architecture fit", "## Flows affected", "## Affected areas", "## Risks"]
    assert "docs/architecture.md" in plan
    flows = plan.split("## Flows affected", 1)[1].split("## Affected areas", 1)[0]
    assert "[NEEDS CLARIFICATION: the toth/ flow documents" in flows
    assert '"not mapped yet"' in flows and '"none"' in flows
