"""Project configuration. See docs/ENGINE.md's `themis.toml` schema."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import tomli_w

CONFIG_FILE = "themis.toml"

_DEFAULT_REQUIRE_APPROVAL = ["specify", "refined", "planned", "tasks"]
_DEFAULT_ASSISTANTS = ["claude-code"]


def _plugin_list(claude: dict) -> list[str] | None:
    if "plugins" not in claude:
        return None
    plugins = claude["plugins"]
    if not isinstance(plugins, list) or not all(isinstance(name, str) for name in plugins):
        raise ValueError("[claude] plugins must be a list of plugin ids")
    return list(plugins)


@dataclass
class GauntletConfig:
    project_name: str = "unnamed-project"
    mode: str = "standalone"
    require_approval: list[str] = field(default_factory=lambda: list(_DEFAULT_REQUIRE_APPROVAL))
    gate_overrides: dict[str, str] = field(default_factory=dict)
    assistants_enabled: list[str] = field(default_factory=lambda: list(_DEFAULT_ASSISTANTS))
    test_coverage_threshold: float = 80.0
    github_issues: bool = False
    github_repo: str | None = None
    claude_plugins: list[str] | None = None
    estimate_sizes: dict | None = None  # `[estimate]` as written; `estimates.size_range` checks it
    checks: dict | None = None  # `[checks]` as written; the `project-checks` gate checks it
    approvals_require_terminal: bool = False
    check_timeout_seconds: object = None  # `[verdict]`; None = the gate's default

    @classmethod
    def load(cls, root: Path) -> "GauntletConfig":
        path = root / CONFIG_FILE
        if not path.exists():
            return cls()
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        project = data.get("project", {})
        phases = data.get("phases", {})
        assistants = data.get("assistants", {})
        guardrails = data.get("guardrails", {})
        github = data.get("github", {})
        claude = data.get("claude", {})
        return cls(
            project_name=project.get("name", "unnamed-project"),
            mode=project.get("mode", "standalone"),
            require_approval=list(phases.get("require_approval", _DEFAULT_REQUIRE_APPROVAL)),
            gate_overrides=dict(data.get("gates", {})),
            assistants_enabled=list(assistants.get("enabled", _DEFAULT_ASSISTANTS)),
            test_coverage_threshold=float(guardrails.get("test_coverage_threshold", 80.0)),
            github_issues=bool(github.get("issues", False)),
            github_repo=github.get("repo"),
            claude_plugins=_plugin_list(claude),
            estimate_sizes=data.get("estimate"),
            checks=data.get("checks"),
            approvals_require_terminal=bool(data.get("approvals", {}).get("require_terminal", False)),
            check_timeout_seconds=data.get("verdict", {}).get("check_timeout_seconds"),
        )

    def save(self, root: Path) -> None:
        data = {
            "project": {"name": self.project_name, "mode": self.mode},
            "phases": {"require_approval": self.require_approval},
            "gates": self.gate_overrides,
            "assistants": {"enabled": self.assistants_enabled},
            "guardrails": {"test_coverage_threshold": self.test_coverage_threshold},
        }
        if self.github_issues or self.github_repo is not None:
            github: dict = {"issues": self.github_issues}
            if self.github_repo is not None:
                github["repo"] = self.github_repo
            data["github"] = github
        if self.claude_plugins is not None:
            data["claude"] = {"plugins": self.claude_plugins}
        if self.estimate_sizes is not None:
            data["estimate"] = self.estimate_sizes
        if self.checks is not None:
            data["checks"] = self.checks
        if self.approvals_require_terminal:
            data["approvals"] = {"require_terminal": True}
        if self.check_timeout_seconds is not None:
            data["verdict"] = {"check_timeout_seconds": self.check_timeout_seconds}
        (root / CONFIG_FILE).write_bytes(tomli_w.dumps(data).encode("utf-8"))

    def strictness_for(self, gate_id: str, default: str) -> str:
        return self.gate_overrides.get(gate_id, default)
