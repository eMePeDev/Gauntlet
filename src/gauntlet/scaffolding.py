"""`gauntlet init`: apply the scaffold shipped inside this package to a project.

The scaffold lives under ``gauntlet/scaffold/`` as package data, in two trees
whose directory *is* each file's ownership class (see specs/init/spec.md FR3):

- ``user/``    — create-only: written when absent, never overwritten.
- ``managed/`` — always refreshed to this release's version.

Paths inside each tree mirror the target project, except that a path segment
starting with ``dot-`` maps to ``.`` (``dot-claude/`` -> ``.claude/``), so no
build tool or OS treats package data as hidden, and ``managed/hooks/*`` go to
the directory git actually runs hooks from (``git rev-parse --git-path
hooks``: ``.git/hooks`` normally, but ``core.hooksPath`` — e.g. husky's
``.husky/`` — and worktrees are honoured).
"""

from __future__ import annotations

import json
import os
import tomllib
from dataclasses import dataclass, field
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path, PurePosixPath

from gauntlet.gates import _run_git
from gauntlet.layout import SPECS_DIR

USER = "user"
MANAGED = "managed"

PROJECT_NAME_PLACEHOLDER = "__PROJECT_NAME__"

CREATED = "created"
REFRESHED = "refreshed"
UNCHANGED = "unchanged"
KEPT = "kept"
STATUSES = (CREATED, REFRESHED, UNCHANGED, KEPT)

_PACKAGE_NAME = "gauntlet-sdd"

HOOKS_DIR = "hooks"
HOOK_MARKER = b"# Managed by gauntlet init"
# Headers written by the old Sanctum-generated installers: hooks carrying them
# are Gauntlet's own, so the first `init` of an existing install refreshes
# them instead of refusing them as foreign.
LEGACY_HOOK_HEADERS = (
    b"# Installed by scripts/install.sh",
    b"# Installed by scripts/install.ps1",
)


@dataclass(frozen=True)
class ScaffoldFile:
    target: PurePosixPath
    content: bytes
    ownership: str


@dataclass
class InitReport:
    entries: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def add(self, status: str, path: str) -> None:
        self.entries.append((status, path))

    def count(self, status: str) -> int:
        return sum(1 for entry_status, _ in self.entries if entry_status == status)

    def format(self) -> str:
        lines = [f"warning: {warning}" for warning in self.warnings]
        lines += [f"{status:<9} {path}" for status, path in self.entries]
        lines += [f"error: {error}" for error in self.errors]
        lines.append("Init: " + ", ".join(f"{self.count(s)} {s}" for s in STATUSES))
        return "\n".join(lines)


def _scaffold_root() -> Traversable:
    return resources.files("gauntlet") / "scaffold"


def _target_path(parts: tuple[str, ...]) -> PurePosixPath:
    mapped = ["." + part[len("dot-"):] if part.startswith("dot-") else part for part in parts]
    return PurePosixPath(*mapped)


def _walk(node: Traversable, parts: tuple[str, ...] = ()):
    for child in sorted(node.iterdir(), key=lambda c: c.name):
        if child.is_dir():
            yield from _walk(child, parts + (child.name,))
        elif child.is_file():
            yield parts + (child.name,), child


def iter_scaffold() -> list[ScaffoldFile]:
    """Every scaffold file with its target path and ownership, sorted by target."""
    files = []
    for ownership in (USER, MANAGED):
        tree = _scaffold_root() / ownership
        for parts, node in _walk(tree):
            files.append(ScaffoldFile(_target_path(parts), node.read_bytes(), ownership))
    return sorted(files, key=lambda f: str(f.target))


def _render(content: bytes, project_name: str) -> bytes:
    return content.replace(PROJECT_NAME_PLACEHOLDER.encode(), project_name.encode("utf-8"))


def version_skew_warning(root: Path) -> str | None:
    """Warn when `root` is a Gauntlet checkout but `init` runs from another install.

    `init` applies the scaffold of the *installed* package; inside a Gauntlet
    checkout that is not the package in use, managed files would be refreshed
    to whatever release happens to be installed — possibly older.
    """
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        return None
    try:
        name = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project", {}).get("name")
    except tomllib.TOMLDecodeError:
        return None
    if name != _PACKAGE_NAME:
        return None
    package_dir = Path(str(resources.files("gauntlet"))).resolve()
    checkout_src = (root / "src").resolve()
    if package_dir.is_relative_to(checkout_src):
        return None
    return (
        f"{root} is a Gauntlet checkout, but this `gauntlet` runs from {package_dir}, "
        "so managed files are refreshed to the installed release, not this checkout's. "
        "Run `uv tool install --editable . --force` here first."
    )


def _git(root: Path, *args: str) -> str | None:
    """Stripped stdout of a git command run in `root`, or None if it fails.

    Raises FileNotFoundError when git itself is not installed.
    """
    output = _run_git(root, list(args))
    return output.strip() if output is not None else None


def hooks_dir(root: Path) -> tuple[Path | None, str | None]:
    """The directory git runs `root`'s hooks from, or (None, reason to skip)."""
    try:
        toplevel = _git(root, "rev-parse", "--show-toplevel")
    except FileNotFoundError:
        if (root / ".git").is_dir():
            return root / ".git" / "hooks", None
        return None, f"git is not installed and {root} has no .git/ — skipped git hooks."
    if toplevel is None:
        return None, (
            f"{root} is not a git repository — skipped git hooks. "
            "Run `git init`, then `gauntlet init` again."
        )
    if Path(toplevel).resolve() != root.resolve():
        return None, (
            f"{root} is inside the git repository at {toplevel}, not at its root — "
            "skipped git hooks, since they would run the verdict from the repository root. "
            "Run `gauntlet init` at the repository root."
        )
    git_path = _git(root, "rev-parse", "--git-path", "hooks")
    return (root / git_path).resolve() if git_path else root / ".git" / "hooks", None


def _is_gauntlet_hook(content: bytes) -> bool:
    return HOOK_MARKER in content or any(header in content for header in LEGACY_HOOK_HEADERS)


def _display(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


def _is_executable(path: Path) -> bool:
    return os.name == "nt" or os.access(path, os.X_OK)


def _apply_hooks(root: Path, hooks: list[ScaffoldFile], force: bool, report: InitReport) -> None:
    directory, skip_reason = hooks_dir(root)
    if directory is None:
        report.warnings.append(skip_reason)
        return

    targets = [(directory / hook.target.name, hook.content) for hook in hooks]
    foreign = [
        target for target, _ in targets
        if target.exists() and not _is_gauntlet_hook(target.read_bytes())
    ]
    if foreign and not force:
        names = ", ".join(_display(root, target) for target in foreign)
        report.errors.append(
            f"{names} exists and was not written by Gauntlet; left every git hook untouched. "
            "Move its checks elsewhere, then run `gauntlet init --force` to replace it."
        )
        return

    directory.mkdir(parents=True, exist_ok=True)
    for target, content in targets:
        rel = _display(root, target)
        if target.exists() and target.read_bytes() == content and _is_executable(target):
            report.add(UNCHANGED, rel)
            continue
        status = REFRESHED if target.exists() else CREATED
        target.write_bytes(content)
        if os.name != "nt":
            target.chmod(0o755)
        report.add(status, rel)


CLAUDE_SETTINGS = ".claude/settings.json"
RTK_SESSION_COMMAND = (
    "(command -v rtk >/dev/null 2>&1 && rtk init -g --auto-patch >/dev/null 2>&1) || true"
)


def merge_rtk_session_hook(root: Path, report: InitReport) -> None:
    """Add the rtk keep-alive `SessionStart` hook to `.claude/settings.json` once.

    Everything else in the file is preserved. A file that does not parse as a
    JSON object is left byte-identical with a warning — never a failure, since
    rtk is optional. Written via temp file + rename only when something changed.
    """
    path = root / CLAUDE_SETTINGS
    try:
        settings = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if not isinstance(settings, dict):
            raise ValueError("top level is not a JSON object")
        session_start = settings.setdefault("hooks", {}).setdefault("SessionStart", [])
        already_present = any(
            hook.get("type") == "command" and hook.get("command") == RTK_SESSION_COMMAND
            for entry in session_start
            for hook in entry.get("hooks", [])
        )
    except (ValueError, AttributeError, TypeError) as exc:
        report.warnings.append(
            f"{CLAUDE_SETTINGS} could not be read as Claude Code settings ({exc}); "
            "left it untouched, so the optional rtk session hook was not added."
        )
        return
    if already_present:
        report.add(UNCHANGED, CLAUDE_SETTINGS)
        return
    session_start.append(
        {
            "hooks": [
                {
                    "type": "command",
                    "command": RTK_SESSION_COMMAND,
                    "statusMessage": "Ensuring rtk is active...",
                }
            ]
        }
    )
    status = REFRESHED if path.exists() else CREATED
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    report.add(status, CLAUDE_SETTINGS)


def apply_scaffold(root: Path, project_name: str, force: bool = False) -> InitReport:
    """Apply the scaffold to `root`. `force` only ever replaces foreign git hooks."""
    report = InitReport()
    skew = version_skew_warning(root)
    if skew:
        report.warnings.append(skew)

    scaffold = iter_scaffold()
    hooks = [f for f in scaffold if f.ownership == MANAGED and f.target.parts[0] == HOOKS_DIR]
    for scaffold_file in scaffold:
        if scaffold_file in hooks:
            continue
        target = root / scaffold_file.target
        content = _render(scaffold_file.content, project_name)
        rel = str(scaffold_file.target)
        if target.exists():
            if scaffold_file.ownership == USER:
                report.add(KEPT, rel)
                continue
            if target.read_bytes() == content:
                report.add(UNCHANGED, rel)
                continue
            target.write_bytes(content)
            report.add(REFRESHED, rel)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        report.add(CREATED, rel)

    specs_dir = root / SPECS_DIR
    if not specs_dir.exists():
        specs_dir.mkdir(parents=True)
        report.add(CREATED, f"{SPECS_DIR}/")

    merge_rtk_session_hook(root, report)

    # Last, so a refused hook never leaves the rest of the setup half-done.
    _apply_hooks(root, hooks, force, report)
    return report
