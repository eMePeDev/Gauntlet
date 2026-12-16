"""The verdict engine: runs every gate and rule pack and reports PASS/BLOCK/WARN.

See docs/ENGINE.md's `gauntlet verdict` section for the exact contract.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from gauntlet.config import GauntletConfig
from gauntlet.gates import (
    evaluate_rule,
    gate_clarifications_resolved,
    gate_constitution_compliance,
    gate_phase_order,
    gate_secret_scan,
    gate_task_diff_sync,
)
from gauntlet.rules import load_rule_packs
from gauntlet.state import ProjectState

_BUILTIN_GATES = {
    "phase-order": gate_phase_order,
    "clarifications-resolved": gate_clarifications_resolved,
    "task-diff-sync": gate_task_diff_sync,
    "constitution-compliance": gate_constitution_compliance,
    "secret-scan": gate_secret_scan,
}

_STAGE_MODE = {"precommit": "staged", "prepush": "range", "ci": "range"}


@dataclass
class GateResult:
    id: str
    passed: bool
    strictness: str
    message: str

    @property
    def blocking(self) -> bool:
        return not self.passed and self.strictness == "hard"


def run_verdict(root: Path, stage: str) -> list[GateResult]:
    mode = _STAGE_MODE.get(stage, "range")
    state = ProjectState.load(root)
    config = GauntletConfig.load(root)

    results = []
    for gate_id, gate_fn in _BUILTIN_GATES.items():
        passed, message = gate_fn(root, state, mode)
        results.append(
            GateResult(id=gate_id, passed=passed, strictness=config.strictness_for(gate_id, "hard"), message=message)
        )

    for rule in load_rule_packs(root):
        passed, message = evaluate_rule(root, rule, mode)
        results.append(
            GateResult(
                id=rule.id,
                passed=passed,
                strictness=config.strictness_for(rule.id, rule.default_strictness),
                message=message,
            )
        )

    return results


def verdict_passed(results: list[GateResult]) -> bool:
    return not any(result.blocking for result in results)


def format_human(results: list[GateResult]) -> str:
    lines = []
    for result in results:
        status = "PASS" if result.passed else ("BLOCK" if result.blocking else "WARN")
        lines.append(f"[{status}] ({result.strictness}) {result.id}: {result.message}")
    blocking_count = sum(1 for r in results if r.blocking)
    if blocking_count:
        lines.append(f"Verdict: FAIL — {blocking_count} hard gate(s) blocking.")
    else:
        lines.append("Verdict: PASS")
    return "\n".join(lines)


def format_json(results: list[GateResult]) -> str:
    return json.dumps(
        {
            "results": [
                {
                    "id": r.id,
                    "passed": r.passed,
                    "strictness": r.strictness,
                    "blocking": r.blocking,
                    "message": r.message,
                }
                for r in results
            ],
            "verdict": "pass" if verdict_passed(results) else "fail",
        },
        indent=2,
    )
