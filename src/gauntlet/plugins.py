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
import os
import re
import shutil
import subprocess
from collections.abc import Callable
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


# --- Dependencies: the plugins themselves and the runtimes they need --------

PRESENT = "present"
INSTALLED = "installed"
OUTDATED = "outdated"
FAILED = "failed"
MANUAL = "manual"
DEPENDENCY_STATUSES = (PRESENT, INSTALLED, OUTDATED, FAILED, MANUAL)

CLAUDE_SHA_REF_FLOOR = (2, 1, 324)
NVM_TAG = "v0.42.0"
HEADROOM_PACKAGE = "headroom-ai[all]==" + next(p.pin for p in PLUGINS if p.id == "headroom").lstrip("v")
RUNTIME_ORDER = ("node", "bun", "headroom")
RUNTIME_FLOORS = {"node": (20, 12, 0), "bun": (1, 2, 16)}
INSTALL_TIMEOUT = 600.0
QUERY_TIMEOUT = 60.0
HEADROOM_NOTE = (
    "headroom: run `headroom wrap claude` yourself to route Claude Code through Headroom's "
    "local proxy; `gauntlet init` never turns it on."
)


@dataclass(frozen=True)
class RunResult:
    returncode: int
    stdout: str = ""
    stderr: str = ""


@dataclass
class Env:
    """Everything dependency handling touches outside Python, injectable for tests."""

    run: Callable[[list[str], Path, float], RunResult]
    which: Callable[[str], str | None]
    windows: bool
    home: Path

    @classmethod
    def real(cls) -> "Env":
        def run(args: list[str], cwd: Path, timeout: float) -> RunResult:
            try:
                done = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
            except subprocess.TimeoutExpired:
                return RunResult(124, "", f"timed out after {int(timeout)}s")
            except OSError as exc:
                return RunResult(127, "", str(exc))
            return RunResult(done.returncode, done.stdout, done.stderr)

        return cls(run=run, which=shutil.which, windows=os.name == "nt", home=Path.home())


@dataclass
class DependencyReport:
    lines: list[tuple[str, str]]
    warnings: list[str]
    notes: list[str]


def _version(text: str) -> tuple[int, ...] | None:
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    return tuple(int(part) for part in match.groups()) if match else None


def _dotted(version: tuple[int, ...]) -> str:
    return ".".join(str(part) for part in version)


def _shell(script: str) -> list[str]:
    return ["bash", "-c", script]


class _Deps:
    def __init__(self, root: Path, env: Env) -> None:
        self.root = root
        self.env = env
        self.out = DependencyReport([], [], [])

    def run(self, args: list[str], timeout: float = INSTALL_TIMEOUT) -> RunResult:
        return self.env.run(args, self.root, timeout)

    def find(self, name: str) -> str | None:
        found = self.env.which(name)
        if found:
            return found
        home = self.env.home
        candidates = {
            "bun": [home / ".bun" / "bin" / "bun"],
            "headroom": [home / ".local" / "bin" / "headroom"],
            "node": sorted((home / ".nvm" / "versions" / "node").glob("*/bin/node"), reverse=True),
        }.get(name, [])
        return next((str(path) for path in candidates if path.exists()), None)

    def record(self, status: str, name: str, manual: str | None = None, why: str = "") -> None:
        self.out.lines.append((status, name))
        if status == FAILED:
            self.out.warnings.append(f"{name} could not be installed{f' ({why})' if why else ''}; install it by hand: {manual}")

    # -- plugins ----------------------------------------------------------

    def plugins(self, plugins: list[Plugin]) -> None:
        if not plugins:
            return
        claude = self.env.which("claude")
        commands = {p: f"claude plugin install {enabled_id(p)} --scope project" for p in plugins}
        if claude is None:
            for plugin in plugins:
                self.record(MANUAL, f"plugin {plugin.id}")
                self.out.notes.append(f"plugin {plugin.id}: `claude` is not on PATH; run `{commands[plugin]}`.")
            return
        version = _version(self.run([claude, "--version"], QUERY_TIMEOUT).stdout)
        if any(p.id == "cartographer" for p in plugins) and (version is None or version < CLAUDE_SHA_REF_FLOOR):
            found = _dotted(version) if version else "unknown"
            self.out.warnings.append(
                f"Claude Code {found} is older than {_dotted(CLAUDE_SHA_REF_FLOOR)}: cartographer is pinned "
                "to a commit, which only that version loads. Update Claude Code (`claude update`)."
            )
        installed = self._installed(claude)
        registered = self._registered(claude)
        for plugin in plugins:
            name = f"plugin {plugin.id}"
            if enabled_id(plugin) in installed:
                self.record(PRESENT, name)
                continue
            # Declaring a marketplace in settings does not register it with the
            # CLI, so `install` would not find the plugin: register it first, at
            # the pin (`add` writes the same entry the settings merge wrote).
            known = registered.get(plugin.marketplace)
            if known != (plugin.repo, plugin.pin):
                source = f"{plugin.repo}@{plugin.pin}"
                result = self.run([claude, "plugin", "marketplace", "add", source, "--scope", "project"])
                if result.returncode == 0 and known is not None:
                    result = self.run([claude, "plugin", "marketplace", "update", plugin.marketplace])
                if result.returncode != 0:
                    manual = f"claude plugin marketplace add {source} --scope project && {commands[plugin]}"
                    self.record(FAILED, name, manual, (result.stderr or result.stdout).strip()[:200])
                    continue
            result = self.run([claude, "plugin", "install", enabled_id(plugin), "--scope", "project"])
            if result.returncode == 0:
                self.record(INSTALLED, name)
            else:
                self.record(FAILED, name, commands[plugin], (result.stderr or result.stdout).strip()[:200])

    def _registered(self, claude: str) -> dict[str, tuple[str, str | None]]:
        result = self.run([claude, "plugin", "marketplace", "list", "--json"], QUERY_TIMEOUT)
        try:
            entries = json.loads(result.stdout) if result.returncode == 0 else []
        except ValueError:
            entries = []
        return {
            str(entry["name"]): (str(entry.get("repo")), entry.get("ref"))
            for entry in (entries if isinstance(entries, list) else [])
            if isinstance(entry, dict) and entry.get("name")
        }

    def _installed(self, claude: str) -> set[str]:
        result = self.run([claude, "plugin", "list", "--json"], QUERY_TIMEOUT)
        try:
            entries = json.loads(result.stdout) if result.returncode == 0 else []
        except ValueError:
            entries = []
        ids = set()
        for entry in entries if isinstance(entries, list) else []:
            if not isinstance(entry, dict):
                continue
            if entry.get("id"):
                ids.add(str(entry["id"]))
            elif entry.get("name") and entry.get("marketplace"):
                ids.add(f"{entry['name']}@{entry['marketplace']}")
        return ids

    # -- runtimes ---------------------------------------------------------

    def runtimes(self, plugins: list[Plugin]) -> None:
        wanted = {runtime for plugin in plugins for runtime in plugin.runtimes}
        for runtime in RUNTIME_ORDER:
            if runtime in wanted:
                getattr(self, f"_{runtime}")()
        if "headroom" in wanted:
            self.out.notes.append(HEADROOM_NOTE)

    def _versioned(self, name: str, install: list[str] | None, manual: str) -> None:
        floor = RUNTIME_FLOORS[name]
        path = self.find(name)
        if path is not None:
            version = _version(self.run([path, "--version"], QUERY_TIMEOUT).stdout)
            if version is not None and version >= floor:
                self.record(PRESENT, name)
            else:
                self.record(OUTDATED, name)
                found = _dotted(version) if version else "unknown"
                self.out.warnings.append(
                    f"{name} {found} is older than {_dotted(floor)}, which claude-mem needs; "
                    f"Gauntlet does not replace it. Upgrade it by hand: {manual}"
                )
            return
        self._install(name, install, manual)

    def _install(self, name: str, install: list[str] | None, manual: str) -> None:
        if install is None:
            self.record(FAILED, name, manual, "no supported install method here")
            return
        result = self.run(install)
        if result.returncode != 0:
            self.record(FAILED, name, manual, (result.stderr or result.stdout).strip()[:200])
            return
        self.record(INSTALLED, name)
        if self.find(name) is None:
            self.out.notes.append(f"{name}: installed; open a new shell so it is on PATH.")

    def _node(self) -> None:
        if self.env.windows:
            command = ["winget", "install", "-e", "--id", "OpenJS.NodeJS.LTS"]
        elif self.env.which("brew"):
            command = ["brew", "install", "node"]
        else:
            command = _shell(
                f"curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/{NVM_TAG}/install.sh | bash"
                ' && . "$HOME/.nvm/nvm.sh" && nvm install --lts'
            )
        manual = " ".join(command) if command[0] != "bash" else command[2]
        self._versioned("node", command, manual)

    def _bun(self) -> None:
        if self.env.windows:
            command = ["powershell", "-c", "irm bun.sh/install.ps1 | iex"]
            manual = 'powershell -c "irm bun.sh/install.ps1 | iex"'
        else:
            command = _shell("curl -fsSL https://bun.sh/install | bash")
            manual = "curl -fsSL https://bun.sh/install | bash"
        self._versioned("bun", command, manual)

    def _headroom(self) -> None:
        manual = f'uv tool install --python 3.13 "{HEADROOM_PACKAGE}"'
        if self.find("headroom") is not None:
            self.record(PRESENT, "headroom")
            return
        uv = self.env.which("uv")
        install = [uv, "tool", "install", "--python", "3.13", HEADROOM_PACKAGE] if uv else None
        self._install("headroom", install, manual)


def ensure_dependencies(root: Path, plugins: list[Plugin], env: Env | None = None) -> DependencyReport:
    """Install each selected plugin for the project, then the runtimes they need.

    Never raises for a failed install: it becomes a `failed` line and a warning
    naming the manual command. An existing runtime is never upgraded or replaced.
    """
    deps = _Deps(root, env or Env.real())
    deps.plugins(plugins)
    deps.runtimes(plugins)
    return deps.out
