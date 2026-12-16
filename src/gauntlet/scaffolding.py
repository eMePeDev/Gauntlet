"""`gauntlet init`: apply the scaffold shipped inside this package to a project.

The scaffold lives under ``gauntlet/scaffold/`` as package data, in two trees
whose directory *is* each file's ownership class (see specs/init/spec.md FR3):

- ``user/``    — create-only: written when absent, never overwritten.
- ``managed/`` — always refreshed to this release's version.

Paths inside each tree mirror the target project, except that a path segment
starting with ``dot-`` maps to ``.`` (``dot-claude/`` -> ``.claude/``), so no
build tool or OS treats package data as hidden.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path, PurePosixPath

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


@dataclass(frozen=True)
class ScaffoldFile:
    target: PurePosixPath
    content: bytes
    ownership: str


@dataclass
class InitReport:
    entries: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    ok: bool = True

    def add(self, status: str, path: str) -> None:
        self.entries.append((status, path))

    def count(self, status: str) -> int:
        return sum(1 for entry_status, _ in self.entries if entry_status == status)

    def format(self) -> str:
        lines = [f"warning: {warning}" for warning in self.warnings]
        lines += [f"{status:<9} {path}" for status, path in self.entries]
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


def apply_scaffold(root: Path, project_name: str) -> InitReport:
    report = InitReport()
    skew = version_skew_warning(root)
    if skew:
        report.warnings.append(skew)

    for scaffold_file in iter_scaffold():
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

    return report
