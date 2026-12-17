from __future__ import annotations

import json
from pathlib import Path

import pytest

from gauntlet.config import CONFIG_FILE, GauntletConfig
from gauntlet.plugins import PLUGINS, enabled_id
from gauntlet.scaffolding import CLAUDE_SETTINGS, REFRESHED, RTK_SESSION_COMMAND, UNCHANGED, apply_scaffold

ENGINE = Path(__file__).resolve().parents[1] / "docs" / "ENGINE.md"


def _settings(root: Path) -> dict:
    return json.loads((root / CLAUDE_SETTINGS).read_text(encoding="utf-8"))


def _write_settings(root: Path, data: dict) -> Path:
    path = root / CLAUDE_SETTINGS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _status(report) -> str | None:
    return {path: status for status, path in report.entries}.get(CLAUDE_SETTINGS)


def _set_plugins(root: Path, toml_value: str) -> None:
    (root / CONFIG_FILE).write_text(f'[project]\nname = "demo"\n\n[claude]\nplugins = {toml_value}\n', encoding="utf-8")


def test_fresh_project_declares_every_plugin_pinned(tmp_path: Path) -> None:
    apply_scaffold(tmp_path, "demo")

    data = _settings(tmp_path)
    for plugin in PLUGINS:
        assert data["extraKnownMarketplaces"][plugin.marketplace] == {
            "source": {"source": "github", "repo": plugin.repo, "ref": plugin.pin}
        }
        assert data["enabledPlugins"][enabled_id(plugin)] is True
    commands = [h["command"] for e in data["hooks"]["SessionStart"] for h in e["hooks"]]
    assert commands == [RTK_SESSION_COMMAND]


def test_second_run_is_unchanged_and_byte_identical(tmp_path: Path) -> None:
    apply_scaffold(tmp_path, "demo")
    before = (tmp_path / CLAUDE_SETTINGS).read_bytes()

    report = apply_scaffold(tmp_path, "demo")

    assert _status(report) == UNCHANGED
    assert (tmp_path / CLAUDE_SETTINGS).read_bytes() == before


def test_other_settings_and_an_explicit_false_are_kept(tmp_path: Path) -> None:
    mem = enabled_id(PLUGINS[1])
    _write_settings(
        tmp_path,
        {
            "permissions": {"allow": ["Bash(npm test)"]},
            "enabledPlugins": {"other@elsewhere": True, mem: False},
            "extraKnownMarketplaces": {"elsewhere": {"source": {"source": "github", "repo": "a/b"}}},
        },
    )

    report = apply_scaffold(tmp_path, "demo")

    data = _settings(tmp_path)
    assert _status(report) == REFRESHED
    assert data["permissions"] == {"allow": ["Bash(npm test)"]}
    assert data["enabledPlugins"]["other@elsewhere"] is True
    assert data["enabledPlugins"][mem] is False
    assert data["extraKnownMarketplaces"]["elsewhere"] == {"source": {"source": "github", "repo": "a/b"}}


def test_an_older_gauntlet_pin_is_bumped(tmp_path: Path) -> None:
    apply_scaffold(tmp_path, "demo")
    headroom = PLUGINS[2]
    data = _settings(tmp_path)
    data["extraKnownMarketplaces"][headroom.marketplace]["source"]["ref"] = "v0.1.0"
    _write_settings(tmp_path, data)

    report = apply_scaffold(tmp_path, "demo")

    assert _status(report) == REFRESHED
    assert _settings(tmp_path)["extraKnownMarketplaces"][headroom.marketplace]["source"]["ref"] == headroom.pin


def test_a_marketplace_pointing_elsewhere_is_left_with_a_warning(tmp_path: Path) -> None:
    cartographer = PLUGINS[0]
    foreign = {"source": {"source": "github", "repo": "someone/fork", "ref": "main"}}
    _write_settings(tmp_path, {"extraKnownMarketplaces": {cartographer.marketplace: foreign}})

    report = apply_scaffold(tmp_path, "demo")

    assert report.ok
    assert _settings(tmp_path)["extraKnownMarketplaces"][cartographer.marketplace] == foreign
    assert any(cartographer.marketplace in warning for warning in report.warnings)


def test_claude_plugins_selects_a_subset(tmp_path: Path) -> None:
    _set_plugins(tmp_path, '["cartographer"]')

    apply_scaffold(tmp_path, "demo")

    data = _settings(tmp_path)
    assert set(data["extraKnownMarketplaces"]) == {PLUGINS[0].marketplace}
    assert set(data["enabledPlugins"]) == {enabled_id(PLUGINS[0])}


def test_unknown_plugin_id_warns_and_is_skipped(tmp_path: Path) -> None:
    _set_plugins(tmp_path, '["headroom", "nope"]')

    report = apply_scaffold(tmp_path, "demo")

    assert report.ok
    assert set(_settings(tmp_path)["enabledPlugins"]) == {enabled_id(PLUGINS[2])}
    assert any("'nope'" in warning for warning in report.warnings)


def test_malformed_claude_plugins_declares_none_with_a_warning(tmp_path: Path) -> None:
    _set_plugins(tmp_path, '"cartographer"')

    report = apply_scaffold(tmp_path, "demo")

    assert report.ok
    assert "enabledPlugins" not in _settings(tmp_path)
    assert any("[claude] plugins" in warning for warning in report.warnings)


@pytest.mark.parametrize(
    "content",
    [
        '{"enabledPlugins": []}\n',
        '{"extraKnownMarketplaces": "x"}\n',
        '{"hooks": []}\n',
        "[]\n",
        '{"enabledPlugins": {,,}\n',
    ],
)
def test_unexpected_settings_left_byte_identical(tmp_path: Path, content: str) -> None:
    path = tmp_path / CLAUDE_SETTINGS
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")

    report = apply_scaffold(tmp_path, "demo")

    assert report.ok
    assert path.read_text(encoding="utf-8") == content
    assert _status(report) is None
    assert any(CLAUDE_SETTINGS in warning for warning in report.warnings)


def test_themis_toml_without_claude_round_trips(tmp_path: Path) -> None:
    (tmp_path / CONFIG_FILE).write_text('[project]\nname = "demo"\n', encoding="utf-8")
    config = GauntletConfig.load(tmp_path)
    assert config.claude_plugins is None

    config.save(tmp_path)

    assert "[claude]" not in (tmp_path / CONFIG_FILE).read_text(encoding="utf-8")
    assert GauntletConfig.load(tmp_path) == config


def test_claude_plugins_round_trips(tmp_path: Path) -> None:
    config = GauntletConfig(project_name="demo", claude_plugins=["headroom"])
    config.save(tmp_path)

    assert GauntletConfig.load(tmp_path) == config


def test_engine_md_lists_every_pin() -> None:
    text = ENGINE.read_text(encoding="utf-8")
    for plugin in PLUGINS:
        row = f"| `{plugin.id}` | `{plugin.repo}` | `{plugin.marketplace}` | `{plugin.pin}` |"
        assert row in text, row
