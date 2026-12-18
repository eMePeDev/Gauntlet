"""The Toth knowledge base's on-disk format. See docs/ENGINE.md.

`toth/<module>/<flow>.md` documents, each starting with YAML front matter
(`module`, `flow`, `covers`, `verified_at`, `tests`), and the index block
of `toth/README.md`. Pure reading and rendering: no git, no project state.
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from gauntlet.layout import TOTH_DIR

INDEX_START = "<!-- toth:index:start -->"
INDEX_END = "<!-- toth:index:end -->"
README = "README.md"

_START_LINE = re.compile(rf"^{re.escape(INDEX_START)}[ \t]*$", re.MULTILINE)
_END_LINE = re.compile(rf"^{re.escape(INDEX_END)}[ \t]*$", re.MULTILINE)
_TITLE = re.compile(r"^# Flow:[ \t]*(.+?)[ \t]*$", re.MULTILINE)
# `path::symbol` in backticks; the path must contain a '.' or '/' so that
# language-level names such as `std::vec` are not taken for file references.
_REFERENCE = re.compile(r"`([^`\s:]*[./][^`\s:]*)::([A-Za-z_][\w.]*)`")
_SKIPPED_DIRS = {".git", ".venv", "node_modules", "__pycache__"}


def parse_front_matter(text: str) -> tuple[dict, str | None]:
    """The YAML mapping between a leading `---` line and the next one, and an error or None.

    Text without front matter gives `({}, None)`.
    """
    if not text.startswith("---"):
        return {}, None
    end = text.find("\n---", 3)
    if end == -1:
        return {}, "front matter is not closed by a '---' line"
    try:
        data = yaml.safe_load(text[3:end])
    except yaml.YAMLError as exc:
        first = str(exc).strip().splitlines()[0] if str(exc).strip() else exc.__class__.__name__
        return {}, f"front matter is not valid YAML ({first})"
    if data is None:
        return {}, None
    if not isinstance(data, dict):
        return {}, "front matter is not a YAML mapping"
    return data, None


@dataclass
class FlowDoc:
    path: str  # relative to the project root, '/'-separated
    module: str
    flow: str
    title: str
    covers: list[str] = field(default_factory=list)
    verified_at: str | None = None
    tests: list[str] = field(default_factory=list)
    body: str = ""
    error: str | None = None


def _string_list(data: dict, key: str) -> tuple[list[str], str | None]:
    value = data.get(key, [])
    if value is None:
        return [], None
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        return [], f"'{key}' must be a list of strings"
    return value, None


def _load_flow(root: Path, file: Path) -> FlowDoc:
    rel = file.relative_to(root).as_posix()
    module, flow = file.parent.name, file.stem
    text = file.read_text(encoding="utf-8")
    title_match = _TITLE.search(text)
    doc = FlowDoc(path=rel, module=module, flow=flow, title=title_match.group(1) if title_match else flow, body=text)
    data, error = parse_front_matter(text)
    if error is None and not data:
        error = "no front matter (module, flow, covers, verified_at, tests)"
    if error is None:
        for key, expected in (("module", module), ("flow", flow)):
            if str(data.get(key, "")) != expected:
                error = f"front matter '{key}' is {data.get(key)!r} but the document is at {rel} (expected {expected!r})"
                break
    if error is None:
        doc.covers, error = _string_list(data, "covers")
    if error is None:
        doc.tests, error = _string_list(data, "tests")
    if error is None and data.get("verified_at") is not None:
        doc.verified_at = str(data["verified_at"])
    doc.error = error
    return doc


def load_flows(root: Path) -> list[FlowDoc]:
    """Every `toth/<module>/<flow>.md` except the modules' README files, sorted by path."""
    toth = root / TOTH_DIR
    if not toth.is_dir():
        return []
    return [_load_flow(root, f) for f in sorted(toth.glob("*/*.md")) if f.name != README]


def modules(root: Path) -> list[str]:
    toth = root / TOTH_DIR
    if not toth.is_dir():
        return []
    return sorted(d.name for d in toth.iterdir() if d.is_dir() and not d.name.startswith("."))


def flows_covering(flows: list[FlowDoc], paths: list[str]) -> list[tuple[FlowDoc, list[str]]]:
    """Each readable flow whose `covers` matches any of `paths`, with the paths it matched."""
    result = []
    for flow in flows:
        if flow.error:
            continue
        matched = [p for p in paths if any(fnmatch.fnmatch(p, glob) for glob in flow.covers)]
        if matched:
            result.append((flow, matched))
    return result


def render_index(root: Path) -> str:
    """The index block's content: one entry per module, its flows below, linked from toth/README.md."""
    flows = load_flows(root)
    names = sorted(set(modules(root)) | {f.module for f in flows})
    if not names:
        return "_No flows mapped yet._"
    lines = []
    for name in names:
        has_readme = (root / TOTH_DIR / name / README).is_file()
        lines.append(f"- [{name}]({name}/{README})" if has_readme else f"- {name}")
        for flow in (f for f in flows if f.module == name):
            lines.append(f"  - [{flow.title}]({name}/{flow.flow}.md)")
    return "\n".join(lines)


def replace_index_block(text: str, content: str) -> str | None:
    """`text` with the lines between its index markers set to `content`; None without exactly one pair."""
    starts, ends = list(_START_LINE.finditer(text)), list(_END_LINE.finditer(text))
    if len(starts) != 1 or len(ends) != 1 or starts[0].start() > ends[0].start():
        return None
    return text[: starts[0].end()] + "\n" + content.rstrip() + "\n" + text[ends[0].start():]


def project_files(root: Path) -> list[str]:
    """Every file under `root`, relative and '/'-separated, skipping VCS and dependency folders."""
    result = []
    stack = [root]
    while stack:
        current = stack.pop()
        for entry in current.iterdir():
            if entry.is_dir():
                if entry.name not in _SKIPPED_DIRS:
                    stack.append(entry)
            elif entry.is_file():
                result.append(entry.relative_to(root).as_posix())
    return sorted(result)


def reference_problems(root: Path, flow: FlowDoc, files: list[str] | None = None) -> list[str]:
    """What in `flow` no longer matches the code: its front matter, references, covers and tests."""
    if flow.error:
        return [f"{flow.path}: {flow.error}"]
    problems = []
    seen = set()
    for match in _REFERENCE.finditer(flow.body):
        path, symbol = match.group(1), match.group(2)
        if (path, symbol) in seen:
            continue
        seen.add((path, symbol))
        target = root / path
        if not target.is_file():
            problems.append(f"{flow.path}: `{path}::{symbol}`: {path} does not exist")
            continue
        name = symbol.split(".")[-1]
        if not re.search(rf"\b{re.escape(name)}\b", target.read_text(encoding="utf-8", errors="replace")):
            problems.append(f"{flow.path}: `{path}::{symbol}`: '{name}' is not found in {path}")
    if flow.covers:
        files = project_files(root) if files is None else files
        for glob in flow.covers:
            if not any(fnmatch.fnmatch(f, glob) for f in files):
                problems.append(f"{flow.path}: covers '{glob}' matches no file")
    for test in flow.tests:
        if not (root / test).exists():
            problems.append(f"{flow.path}: test '{test}' does not exist")
    return problems
