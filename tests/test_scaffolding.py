from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.config import GauntletConfig
from gauntlet.rules import load_rule_packs
from gauntlet.scaffolding import (
    CREATED,
    KEPT,
    MANAGED,
    REFRESHED,
    UNCHANGED,
    USER,
    _target_path,
    apply_scaffold,
    iter_scaffold,
    version_skew_warning,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner()

BUILTIN_IDS = {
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


def _statuses(report) -> dict[str, str]:
    return {path: status for status, path in report.entries}


def _mtimes(root: Path) -> dict[str, int]:
    return {
        str(p.relative_to(root)): p.stat().st_mtime_ns
        for p in root.rglob("*")
        if p.is_file()
    }


def test_scaffold_ownership_classes() -> None:
    files = {str(f.target): f.ownership for f in iter_scaffold()}
    assert files["core/memory/constitution.md"] == USER
    assert files["themis.toml"] == USER
    assert files["themis/README.md"] == MANAGED
    for rule_id in BUILTIN_IDS:
        assert files[f"themis/rules/{rule_id}.md"] == USER
        assert files[f"themis/rules/builtin/{rule_id}.yaml"] == MANAGED


def test_init_on_empty_dir_creates_everything(tmp_path: Path) -> None:
    report = apply_scaffold(tmp_path, "demo")

    statuses = _statuses(report)
    assert report.ok
    assert set(statuses.values()) == {CREATED}
    assert (tmp_path / "specs").is_dir()
    constitution = (tmp_path / "core/memory/constitution.md").read_text(encoding="utf-8")
    assert "# demo Constitution" in constitution
    assert "__PROJECT_NAME__" not in constitution
    config = GauntletConfig.load(tmp_path)
    assert config.project_name == "demo"
    assert config.mode == "standalone"
    assert config.require_approval == ["specify", "refined", "planned", "tasks"]
    assert {rule.id for rule in load_rule_packs(tmp_path)} == BUILTIN_IDS


def test_adopter_constitution_has_no_gauntlet_only_principles(tmp_path: Path) -> None:
    apply_scaffold(tmp_path, "demo")
    constitution = (tmp_path / "core/memory/constitution.md").read_text(encoding="utf-8")
    assert "Sanctum" not in constitution
    assert "Atlas" not in constitution
    assert "## Identity" not in constitution
    assert "gauntlet verdict" in constitution
    assert "requires_tests: true" in constitution


def test_second_run_changes_nothing(tmp_path: Path) -> None:
    apply_scaffold(tmp_path, "demo")
    before = _mtimes(tmp_path)

    report = apply_scaffold(tmp_path, "demo")

    assert set(_statuses(report).values()) <= {UNCHANGED, KEPT}
    assert _mtimes(tmp_path) == before


def test_user_owned_kept_and_managed_refreshed(tmp_path: Path) -> None:
    apply_scaffold(tmp_path, "demo")
    constitution = tmp_path / "core/memory/constitution.md"
    readme = tmp_path / "themis/README.md"
    constitution.write_text("my own constitution\n", encoding="utf-8")
    readme.write_text("hand edited\n", encoding="utf-8")

    report = apply_scaffold(tmp_path, "demo")

    statuses = _statuses(report)
    assert statuses["core/memory/constitution.md"] == KEPT
    assert constitution.read_text(encoding="utf-8") == "my own constitution\n"
    assert statuses["themis/README.md"] == REFRESHED
    assert readme.read_bytes() == (REPO_ROOT / "src/gauntlet/scaffold/managed/themis/README.md").read_bytes()


def test_init_never_touches_state_specs_or_project_rules(tmp_path: Path) -> None:
    state = tmp_path / "core/state.json"
    spec = tmp_path / "specs/checkout/spec.md"
    project_rule = tmp_path / "themis/rules/GR-team-rule.yaml"
    for path, text in ((state, "{}\n"), (spec, "# spec\n"), (project_rule, "id: GR-team-rule\n")):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    report = apply_scaffold(tmp_path, "demo")

    touched = {path for _, path in report.entries}
    assert not {"core/state.json", "specs/checkout/spec.md", "themis/rules/GR-team-rule.yaml"} & touched
    assert state.read_text(encoding="utf-8") == "{}\n"
    assert spec.read_text(encoding="utf-8") == "# spec\n"
    assert project_rule.read_text(encoding="utf-8") == "id: GR-team-rule\n"


def test_version_skew_warning_only_for_other_gauntlet_checkouts(tmp_path: Path) -> None:
    assert version_skew_warning(tmp_path) is None

    (tmp_path / "pyproject.toml").write_text('[project]\nname = "someone-else"\n', encoding="utf-8")
    assert version_skew_warning(tmp_path) is None

    (tmp_path / "pyproject.toml").write_text('[project]\nname = "gauntlet-sdd"\n', encoding="utf-8")
    warning = version_skew_warning(tmp_path)
    assert warning is not None
    assert "uv tool install --editable . --force" in warning

    # The checkout this test suite runs from is the package in use.
    assert version_skew_warning(REPO_ROOT) is None


def test_cli_init_reports_and_uses_folder_name(tmp_path: Path) -> None:
    root = tmp_path / "shop"

    result = runner.invoke(app, ["init", "--path", str(root)])

    assert result.exit_code == 0, result.output
    assert "created   core/memory/constitution.md" in result.output
    assert result.output.strip().splitlines()[-1].startswith("Init: ")
    assert "# shop Constitution" in (root / "core/memory/constitution.md").read_text(encoding="utf-8")


def test_cli_init_prints_skew_warning_first(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "gauntlet-sdd"\n', encoding="utf-8")

    result = runner.invoke(app, ["init", "--path", str(tmp_path), "--name", "fork"])

    assert result.exit_code == 0, result.output
    assert result.output.splitlines()[0].startswith("warning: ")


def test_scaffold_files_are_byte_exact_copies_of_this_repo_guardrails() -> None:
    by_target = {str(f.target): f for f in iter_scaffold()}
    for rule_id in BUILTIN_IDS:
        for rel in (f"themis/rules/{rule_id}.md", f"themis/rules/builtin/{rule_id}.yaml"):
            assert by_target[rel].content == (REPO_ROOT / rel).read_bytes(), rel


def test_dot_prefixed_segments_map_to_hidden_paths() -> None:
    assert str(_target_path(("dot-claude", "commands", "x.md"))) == ".claude/commands/x.md"
    assert str(_target_path(("themis", "dot-keep"))) == "themis/.keep"
    assert str(_target_path(("themis", "README.md"))) == "themis/README.md"


def test_architecture_doc_is_user_owned_and_written_once(tmp_path: Path) -> None:
    assert {str(f.target): f.ownership for f in iter_scaffold()}["docs/architecture.md"] == USER

    report = apply_scaffold(tmp_path, "shop")

    doc = tmp_path / "docs/architecture.md"
    assert _statuses(report)["docs/architecture.md"] == CREATED
    text = doc.read_text(encoding="utf-8")
    assert text.startswith("# shop Architecture\n")
    for section in ["## Style", "## Layers", "## Dependency rule", "## Where things go", "## Exceptions"]:
        assert section in text
    assert "import_boundaries" in text
    assert "NEEDS CLARIFICATION" not in text

    doc.write_text("# shop Architecture\n\nOurs.\n", encoding="utf-8")
    report = apply_scaffold(tmp_path, "shop")
    assert _statuses(report)["docs/architecture.md"] == KEPT
    assert doc.read_text(encoding="utf-8") == "# shop Architecture\n\nOurs.\n"


def test_adopter_constitution_points_to_architecture_doc(tmp_path: Path) -> None:
    apply_scaffold(tmp_path, "shop")
    constitution = (tmp_path / "core/memory/constitution.md").read_text(encoding="utf-8")
    assert "8. **Code follows `docs/architecture.md`.**" in constitution


def test_toth_files_are_user_owned_and_written_once(tmp_path: Path) -> None:
    owners = {str(f.target): f.ownership for f in iter_scaffold()}
    assert owners["toth/README.md"] == USER
    assert owners["toth/glossary.md"] == USER

    report = apply_scaffold(tmp_path, "shop")

    readme, glossary = tmp_path / "toth/README.md", tmp_path / "toth/glossary.md"
    assert _statuses(report)["toth/README.md"] == CREATED
    assert _statuses(report)["toth/glossary.md"] == CREATED
    text = readme.read_text(encoding="utf-8")
    assert text.startswith("# shop — Toth\n")
    assert "<!-- toth:index:start -->\n_No flows mapped yet._\n<!-- toth:index:end -->\n" in text
    for doc in (readme, glossary):
        assert "NEEDS CLARIFICATION" not in doc.read_text(encoding="utf-8")

    readme.write_text("# shop — Toth\n\nOurs.\n", encoding="utf-8")
    glossary.write_text("# Glossary\n\nOurs.\n", encoding="utf-8")
    report = apply_scaffold(tmp_path, "shop")
    assert _statuses(report)["toth/README.md"] == KEPT
    assert _statuses(report)["toth/glossary.md"] == KEPT
    assert readme.read_text(encoding="utf-8") == "# shop — Toth\n\nOurs.\n"
    assert glossary.read_text(encoding="utf-8") == "# Glossary\n\nOurs.\n"


def test_fresh_toth_index_is_already_current(tmp_path: Path) -> None:
    from gauntlet.flows import run_toth_index

    apply_scaffold(tmp_path, "shop")

    assert run_toth_index(tmp_path)[1] is False
