"""Claude Code plugins that `gauntlet init` ships. See specs/plugins/spec.md.

`PLUGINS` is the only place the pins live: bumping one is a one-line change
here plus the pin table in docs/ENGINE.md (a test keeps the two in step).
Every marketplace is pinned through the `ref` of its `github` source — a tag
where the repository publishes one, a full commit SHA otherwise — because
`enabledPlugins` takes only a boolean and all three marketplaces list their
plugins by relative path, so the marketplace `ref` pins the plugin code too.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from gauntlet.config import GauntletConfig

CREATED = "created"
REFRESHED = "refreshed"
UNCHANGED = "unchanged"


@dataclass(frozen=True)
class Plugin:
    id: str
    marketplace: str
    repo: str
    pin: str
    runtimes: tuple[str, ...] = ()


PLUGINS: tuple[Plugin, ...] = (
    Plugin(
        id="cartographer",
        marketplace="cartographer-marketplace",
        repo="kingbootoshi/cartographer",
        pin="a62d16981b6aa1f5f6ef56701c49b81a16a8e30a",
    ),
    Plugin(
        id="claude-mem",
        marketplace="thedotmack",
        repo="thedotmack/claude-mem",
        pin="v17.13.0",
        runtimes=("node", "bun"),
    ),
    Plugin(
        id="headroom",
        marketplace="headroom-marketplace",
        repo="headroomlabs-ai/headroom",
        pin="v0.46.0",
        runtimes=("headroom",),
    ),
)


def enabled_id(plugin: Plugin) -> str:
    return f"{plugin.id}@{plugin.marketplace}"


def marketplace_source(plugin: Plugin) -> dict:
    return {"source": "github", "repo": plugin.repo, "ref": plugin.pin}


def selected(config: GauntletConfig) -> tuple[list[Plugin], list[str]]:
    """The plugins `[claude] plugins` asks for, in catalogue order (absent = all)."""
    if config.claude_plugins is None:
        return list(PLUGINS), []
    known = {plugin.id for plugin in PLUGINS}
    warnings = [
        f"themis.toml [claude] plugins: unknown plugin '{name}' skipped "
        f"(known: {', '.join(p.id for p in PLUGINS)})."
        for name in config.claude_plugins
        if name not in known
    ]
    wanted = set(config.claude_plugins)
    return [plugin for plugin in PLUGINS if plugin.id in wanted], warnings


def _object(settings: dict, key: str) -> dict:
    value = settings.setdefault(key, {})
    if not isinstance(value, dict):
        raise ValueError(f"'{key}' is not a JSON object")
    return value


def _add_rtk_hook(settings: dict, command: str) -> bool:
    session_start = _object(settings, "hooks").setdefault("SessionStart", [])
    if any(
        hook.get("type") == "command" and hook.get("command") == command
        for entry in session_start
        for hook in entry.get("hooks", [])
    ):
        return False
    session_start.append(
        {"hooks": [{"type": "command", "command": command, "statusMessage": "Ensuring rtk is active..."}]}
    )
    return True


def _declare(settings: dict, plugin: Plugin, path: str, warnings: list[str]) -> bool:
    changed = False
    marketplaces = _object(settings, "extraKnownMarketplaces")
    entry = marketplaces.get(plugin.marketplace)
    if entry is None:
        marketplaces[plugin.marketplace] = {"source": marketplace_source(plugin)}
        changed = True
    else:
        source = entry.get("source") if isinstance(entry, dict) else None
        if isinstance(source, dict) and source.get("source") == "github" and source.get("repo") == plugin.repo:
            if source.get("ref") != plugin.pin:
                source["ref"] = plugin.pin
                changed = True
        else:
            warnings.append(
                f"{path}: marketplace '{plugin.marketplace}' points somewhere other than "
                f"github:{plugin.repo}; left it as it is, so {plugin.id} is not pinned by Gauntlet."
            )
    enabled = _object(settings, "enabledPlugins")
    if enabled_id(plugin) not in enabled:
        enabled[enabled_id(plugin)] = True
        changed = True
    return changed


def merge_claude_settings(
    root: Path, path: str, rtk_command: str, plugins: list[Plugin]
) -> tuple[str | None, list[str]]:
    """Merge the rtk hook and `plugins` into the settings file at `root / path`.

    Only missing keys are added; the one existing value changed is the `ref` of
    a marketplace Gauntlet declared at another pin of the same repository. A
    file that is not a JSON object, or whose `hooks`, `extraKnownMarketplaces`
    or `enabledPlugins` is not an object, is left byte-identical. Returns the
    file's status (None when left untouched) and any warnings.
    """
    target = root / path
    warnings: list[str] = []
    try:
        settings = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
        if not isinstance(settings, dict):
            raise ValueError("top level is not a JSON object")
        changed = _add_rtk_hook(settings, rtk_command)
        for plugin in plugins:
            changed = _declare(settings, plugin, path, warnings) or changed
    except (ValueError, AttributeError, TypeError) as exc:
        return None, [
            f"{path} could not be read as Claude Code settings ({exc}); left it untouched, "
            "so neither the optional rtk session hook nor the Claude Code plugins were added."
        ]
    if not changed:
        return UNCHANGED, warnings
    status = REFRESHED if target.exists() else CREATED
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    tmp.replace(target)
    return status, warnings
