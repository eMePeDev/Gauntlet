"""The `gauntlet toth` subcommands: find the flows covering files, refresh the index.

See docs/ENGINE.md. The format itself lives in `toth.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from gauntlet import toth
from gauntlet.layout import TOTH_DIR


class TothError(Exception):
    """A `gauntlet toth` command cannot run; the message says why."""


@dataclass
class FindMatch:
    path: str
    title: str
    matched: list[str]


def _require_toth(root: Path) -> Path:
    folder = root / TOTH_DIR
    if not folder.is_dir():
        raise TothError(f"no {TOTH_DIR}/ folder in this project — `gauntlet init` creates it")
    return folder


def _relative(root: Path, path: str) -> str:
    candidate = Path(path)
    if candidate.is_absolute():
        try:
            return candidate.resolve().relative_to(root).as_posix()
        except ValueError:
            return candidate.as_posix()
    text = candidate.as_posix()
    return text[2:] if text.startswith("./") else text


def run_toth_find(root: Path, paths: list[str]) -> tuple[list[FindMatch], list[str]]:
    """Flows whose `covers` match any of `paths`, plus warnings for flows that could not be read."""
    _require_toth(root)
    flows = toth.load_flows(root)
    warnings = [f"{f.path} skipped: {f.error}" for f in flows if f.error]
    wanted = [_relative(root, p) for p in paths]
    matches = [FindMatch(f.path, f.title, matched) for f, matched in toth.flows_covering(flows, wanted)]
    return matches, warnings


def run_toth_index(root: Path) -> tuple[Path, bool]:
    """Rewrite the index block of toth/README.md; returns the file and whether it changed."""
    readme = _require_toth(root) / toth.README
    if not readme.is_file():
        raise TothError(f"{TOTH_DIR}/{toth.README} does not exist — `gauntlet init` creates it")
    text = readme.read_text(encoding="utf-8")
    updated = toth.replace_index_block(text, toth.render_index(root))
    if updated is None:
        raise TothError(
            f"{TOTH_DIR}/{toth.README} needs exactly one '{toth.INDEX_START}' line followed by one "
            f"'{toth.INDEX_END}' line"
        )
    if updated == text:
        return readme, False
    readme.write_text(updated, encoding="utf-8")
    return readme, True
