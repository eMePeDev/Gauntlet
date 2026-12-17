from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.config import CONFIG_FILE
from gauntlet.plugins import (
    FAILED,
    HEADROOM_PACKAGE,
    INSTALLED,
    MANUAL,
    OUTDATED,
    PLUGINS,
    PRESENT,
    Env,
    RunResult,
    enabled_id,
)
from gauntlet.scaffolding import apply_scaffold

ALL_IDS = [enabled_id(p) for p in PLUGINS]


class FakeEnv:
    """A PATH, a set of installed plugins and scripted command results."""

    def __init__(
        self, tmp: Path, on_path=(), versions=None, installed=(), fail=(), windows=False, claude="2.1.400", registered=None
    ):
        self.home = tmp / "home"
        self.home.mkdir(exist_ok=True)
        self.on_path = set(on_path)
        self.versions = {"node": "v22.1.0", "bun": "1.3.0", **(versions or {})}
        self.claude_version = claude
        self.installed = set(installed)
        self.registered = dict(registered or {})
        self.fail = set(fail)
        self.windows = windows
        self.calls: list[list[str]] = []

    def which(self, name: str) -> str | None:
        return f"/bin/{name}" if name in self.on_path else None

    def run(self, args: list[str], cwd: Path, timeout: float) -> RunResult:
        self.calls.append(list(args))
        tool = Path(args[0]).name
        if args[1:] == ["--version"]:
            return RunResult(0, self.claude_version if tool == "claude" else self.versions.get(tool, ""))
        if args[1:4] == ["plugin", "marketplace", "list"]:
            rows = [{"name": n, "source": "github", "repo": r, "ref": ref} for n, (r, ref) in self.registered.items()]
            return RunResult(0, json.dumps(rows))
        if args[1:3] == ["plugin", "list"]:
            return RunResult(0, json.dumps([{"id": i, "scope": "project"} for i in sorted(self.installed)]))
        key = self._key(args)
        if key in self.fail:
            return RunResult(1, "", f"{key} broke")
        return RunResult(0)

    @staticmethod
    def _key(args: list[str]) -> str:
        text = " ".join(args)
        for key in ("marketplace add", "plugin install", "brew install node", "nvm", "winget", "bun.sh", "headroom-ai"):
            if key in text:
                return key
        return text

    def env(self) -> Env:
        return Env(run=self.run, which=self.which, windows=self.windows, home=self.home)

    def installs(self) -> list[str]:
        def is_query(c: list[str]) -> bool:
            return c[1:] == ["--version"] or c[1:3] == ["plugin", "list"] or c[1:4] == ["plugin", "marketplace", "list"]

        return [" ".join(c) for c in self.calls if not is_query(c)]


def _deps(report) -> dict[str, str]:
    return {name: status for status, name in report.dependencies}


def _init(tmp_path: Path, fake: FakeEnv, **kwargs):
    root = tmp_path / "project"
    root.mkdir(exist_ok=True)
    return apply_scaffold(root, "demo", env=fake.env(), **kwargs)


def test_everything_missing_gets_installed(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "brew", "uv"})

    report = _init(tmp_path, fake)

    assert report.ok
    assert _deps(report) == {
        "plugin cartographer": INSTALLED,
        "plugin claude-mem": INSTALLED,
        "plugin headroom": INSTALLED,
        "node": INSTALLED,
        "bun": INSTALLED,
        "headroom": INSTALLED,
    }
    installs = fake.installs()
    for plugin in PLUGINS:
        add = f"/bin/claude plugin marketplace add {plugin.repo}@{plugin.pin} --scope project"
        install = f"/bin/claude plugin install {enabled_id(plugin)} --scope project"
        assert installs.index(add) < installs.index(install)
    assert "brew install node" in installs
    assert any("bun.sh/install | bash" in c for c in installs)
    assert f"/bin/uv tool install --python 3.13 {HEADROOM_PACKAGE}" in installs


def test_everything_present_makes_no_install_call(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "node", "bun", "headroom", "uv"}, installed=ALL_IDS)

    report = _init(tmp_path, fake)

    assert set(_deps(report).values()) == {PRESENT}
    assert fake.installs() == []


def test_a_failed_install_is_a_warning_and_exit_zero(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "brew", "uv", "bun", "headroom"}, fail={"brew install node", "plugin install"})

    report = _init(tmp_path, fake)

    assert report.ok
    assert _deps(report)["node"] == FAILED
    assert _deps(report)["plugin claude-mem"] == FAILED
    assert any("brew install node" in w and "node could not be installed" in w for w in report.warnings)
    assert any("claude plugin install claude-mem@thedotmack --scope project" in w for w in report.warnings)


def test_old_node_is_reported_never_replaced(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "node", "bun", "headroom", "brew"}, versions={"node": "v18.19.0"}, installed=ALL_IDS)

    report = _init(tmp_path, fake)

    assert _deps(report)["node"] == OUTDATED
    assert any("node 18.19.0 is older than 20.12.0" in w for w in report.warnings)
    assert fake.installs() == []


def test_without_homebrew_node_comes_from_pinned_nvm(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "bun", "headroom"}, installed=ALL_IDS)

    _init(tmp_path, fake)

    (install,) = fake.installs()
    assert "nvm-sh/nvm/v0.42.0/install.sh" in install and "nvm install --lts" in install


def test_windows_uses_winget_and_bun_powershell(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "headroom"}, installed=ALL_IDS, windows=True)

    _init(tmp_path, fake)

    installs = fake.installs()
    assert "winget install -e --id OpenJS.NodeJS.LTS" in installs
    assert "powershell -c irm bun.sh/install.ps1 | iex" in installs


def test_without_claude_plugins_are_a_manual_step(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"node", "bun", "headroom"})

    report = _init(tmp_path, fake)

    assert report.ok
    assert all(_deps(report)[f"plugin {p.id}"] == MANUAL for p in PLUGINS)
    for plugin_id in ALL_IDS:
        assert any(f"claude plugin install {plugin_id} --scope project" in n for n in report.notes)
    assert fake.installs() == []


def test_old_claude_code_warns_about_cartographer(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "node", "bun", "headroom"}, installed=ALL_IDS, claude="2.1.273 (Claude Code)")

    report = _init(tmp_path, fake)

    assert any("Claude Code 2.1.273 is older than 2.1.324" in w and "cartographer" in w for w in report.warnings)


def test_no_deps_runs_nothing(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "brew", "uv"})

    report = _init(tmp_path, fake, deps=False)

    assert fake.calls == []
    assert report.dependencies == []
    assert "Dependencies:" not in report.format()


def test_cli_no_deps_flag(tmp_path: Path, monkeypatch) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "brew", "uv"})
    monkeypatch.setattr(Env, "real", classmethod(lambda cls: fake.env()))

    result = CliRunner().invoke(app, ["init", "--path", str(tmp_path / "p"), "--no-deps"])

    assert result.exit_code == 0, result.output
    assert fake.calls == []


def test_deselected_plugins_install_no_runtime(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / CONFIG_FILE).write_text('[claude]\nplugins = ["cartographer"]\n', encoding="utf-8")
    fake = FakeEnv(tmp_path, on_path={"claude", "brew", "uv"})

    report = apply_scaffold(root, "demo", env=fake.env())

    assert _deps(report) == {"plugin cartographer": INSTALLED}
    assert fake.installs() == [
        f"/bin/claude plugin marketplace add kingbootoshi/cartographer@{PLUGINS[0].pin} --scope project",
        "/bin/claude plugin install cartographer@cartographer-marketplace --scope project",
    ]


def test_headroom_install_matches_its_pin_and_the_proxy_is_never_started(tmp_path: Path) -> None:
    headroom = next(p for p in PLUGINS if p.id == "headroom")
    assert HEADROOM_PACKAGE == f"headroom-ai[all]=={headroom.pin.lstrip('v')}"
    fake = FakeEnv(tmp_path, on_path={"claude", "node", "bun", "uv"}, installed=ALL_IDS)

    report = _init(tmp_path, fake)

    assert not any("wrap" in " ".join(call) for call in fake.calls)
    assert any("headroom wrap claude" in note for note in report.notes)


def test_report_prints_dependencies_before_the_init_line(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "node", "bun", "headroom"}, installed=ALL_IDS)

    lines = _init(tmp_path, fake).format().splitlines()

    assert "present   node" in lines
    assert lines[-2] == "Dependencies: 6 present, 0 installed, 0 outdated, 0 failed, 0 manual"
    assert lines[-1].startswith("Init: ")


def _registered_at_pins() -> dict:
    return {p.marketplace: (p.repo, p.pin) for p in PLUGINS}


def test_a_marketplace_registered_at_its_pin_is_not_added_again(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "node", "bun", "headroom"}, registered=_registered_at_pins())

    _init(tmp_path, fake)

    assert fake.installs() == [f"/bin/claude plugin install {i} --scope project" for i in ALL_IDS]


def test_a_marketplace_at_an_old_ref_is_re_added_and_updated(tmp_path: Path) -> None:
    registered = _registered_at_pins()
    registered["headroom-marketplace"] = ("headroomlabs-ai/headroom", "v0.1.0")
    fake = FakeEnv(tmp_path, on_path={"claude", "node", "bun", "headroom"}, registered=registered)

    _init(tmp_path, fake)

    installs = fake.installs()
    assert "/bin/claude plugin marketplace add headroomlabs-ai/headroom@v0.46.0 --scope project" in installs
    assert "/bin/claude plugin marketplace update headroom-marketplace" in installs


def test_a_failed_marketplace_add_fails_the_plugin_with_both_commands(tmp_path: Path) -> None:
    fake = FakeEnv(tmp_path, on_path={"claude", "node", "bun", "headroom"}, fail={"marketplace add"})

    report = _init(tmp_path, fake)

    assert report.ok
    assert all(_deps(report)[f"plugin {p.id}"] == FAILED for p in PLUGINS)
    assert not any("plugin install" in c for c in fake.installs())
    assert any(
        "claude plugin marketplace add thedotmack/claude-mem@v17.13.0 --scope project && "
        "claude plugin install claude-mem@thedotmack --scope project" in w
        for w in report.warnings
    )
