from __future__ import annotations

from pathlib import Path

from gauntlet.config import GauntletConfig


def test_config_missing_file_returns_defaults(tmp_path: Path) -> None:
    config = GauntletConfig.load(tmp_path)

    assert config.project_name == "unnamed-project"
    assert config.mode == "standalone"
    assert config.require_approval == ["specify", "refined", "planned", "tasks"]
    assert config.gate_overrides == {}
    assert config.assistants_enabled == ["claude-code"]
    assert config.test_coverage_threshold == 80.0


def test_config_round_trips(tmp_path: Path) -> None:
    config = GauntletConfig(
        project_name="demo",
        mode="standalone",
        require_approval=["specify"],
        gate_overrides={"secret-scan": "soft"},
        assistants_enabled=["claude-code"],
        test_coverage_threshold=90.0,
    )
    config.save(tmp_path)

    loaded = GauntletConfig.load(tmp_path)
    assert loaded == config


def test_strictness_for_uses_override_or_default() -> None:
    config = GauntletConfig(gate_overrides={"secret-scan": "soft"})

    assert config.strictness_for("secret-scan", "hard") == "soft"
    assert config.strictness_for("phase-order", "hard") == "hard"


def test_estimate_sizes_round_trip_and_stay_absent_by_default(tmp_path: Path) -> None:
    GauntletConfig(estimate_sizes={"M": [2, 3]}).save(tmp_path)
    assert GauntletConfig.load(tmp_path).estimate_sizes == {"M": [2, 3]}

    GauntletConfig().save(tmp_path)
    assert "estimate" not in (tmp_path / "themis.toml").read_text(encoding="utf-8")
