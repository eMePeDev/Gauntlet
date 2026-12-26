from __future__ import annotations

from pathlib import Path

from gauntlet.rules import load_rule_packs

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_load_rule_packs_returns_all_builtins() -> None:
    rules = load_rule_packs(REPO_ROOT)
    ids = {rule.id for rule in rules}

    builtin_ids = {p.stem for p in (REPO_ROOT / "themis" / "rules" / "builtin").glob("*.yaml")}
    assert builtin_ids == {
        "GR-adr-required",
        "GR-commit-format",
        "GR-large-diff-warning",
        "GR-mvp-sized-tasks",
        "GR-no-quality-drift",
        "GR-ownership-boundary",
        "GR-sensor-verified-done",
        "GR-session-handoff",
        "GR-verify-before-done",
        "GR-toth-freshness",
        "GR-toth-references",
        "GR-toth-index",
        "GR-toth-consult",
        "GR-estimate-recorded",
    }
    assert builtin_ids <= ids

    adr = next(rule for rule in rules if rule.id == "GR-adr-required")
    assert adr.kind == "path_requires_companion"
    assert adr.applies_to == {"phase": ["implement"]}
    assert adr.params["companion_glob"] == "docs/adr/*"


def test_project_rule_pack_overrides_builtin(tmp_path: Path) -> None:
    builtin_dir = tmp_path / "themis" / "rules" / "builtin"
    builtin_dir.mkdir(parents=True)
    (builtin_dir / "GR-adr-required.yaml").write_text(
        "id: GR-adr-required\n"
        "description: builtin\n"
        "kind: path_requires_companion\n"
        "default_strictness: soft\n",
        encoding="utf-8",
    )
    (tmp_path / "themis" / "rules" / "GR-adr-required.yaml").write_text(
        "id: GR-adr-required\n"
        "description: project override\n"
        "kind: path_requires_companion\n"
        "default_strictness: hard\n",
        encoding="utf-8",
    )

    rules = load_rule_packs(tmp_path)

    assert len(rules) == 1
    assert rules[0].default_strictness == "hard"
    assert rules[0].description == "project override"
