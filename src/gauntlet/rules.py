"""Rule pack schema + loader. See docs/ENGINE.md's `verdict` section."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from gauntlet.layout import GUARDRAILS_DIR


@dataclass
class RuleDefinition:
    id: str
    description: str
    kind: str
    default_strictness: str = "soft"
    applies_to: dict | None = None
    params: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> "RuleDefinition":
        return cls(
            id=data["id"],
            description=data["description"],
            kind=data["kind"],
            default_strictness=data.get("default_strictness", "soft"),
            applies_to=data.get("applies_to"),
            params=data.get("params", {}),
        )


def load_rule_packs(root: Path) -> list[RuleDefinition]:
    rules_dir = root / GUARDRAILS_DIR / "rules"
    rules: dict[str, RuleDefinition] = {}

    for path in sorted((rules_dir / "builtin").glob("*.yaml")):
        rule = RuleDefinition.from_dict(yaml.safe_load(path.read_text(encoding="utf-8")))
        rules[rule.id] = rule

    for path in sorted(rules_dir.glob("*.yaml")):
        rule = RuleDefinition.from_dict(yaml.safe_load(path.read_text(encoding="utf-8")))
        rules[rule.id] = rule

    return list(rules.values())
