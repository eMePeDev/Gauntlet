from __future__ import annotations

import json
from pathlib import Path

from gauntlet.phases import run_specify


def test_run_specify_writes_spec_with_description(tmp_path: Path) -> None:
    out = run_specify(tmp_path, "checkout", "Let users check out with a saved card")

    assert out == tmp_path / "specs" / "checkout" / "spec.md"
    content = out.read_text(encoding="utf-8")
    assert "# Feature Specification: checkout" in content
    assert "Let users check out with a saved card" in content
    assert "[NEEDS CLARIFICATION: primary user scenario not yet described]" in content
    assert "`gauntlet refine checkout` will refuse to approve" in content


def test_run_specify_without_description_uses_clarification_placeholder(tmp_path: Path) -> None:
    out = run_specify(tmp_path, "checkout", "")

    content = out.read_text(encoding="utf-8")
    assert "[NEEDS CLARIFICATION: describe this feature]" in content


def test_run_specify_records_state(tmp_path: Path) -> None:
    run_specify(tmp_path, "checkout", "desc")

    state = json.loads((tmp_path / "core" / "state.json").read_text(encoding="utf-8"))
    feature = state["features"]["checkout"]
    assert feature["phase"] == "specify"
    assert feature["artifacts"]["specify"]["approved"] is False
    assert len(feature["artifacts"]["specify"]["hash"]) == 64
