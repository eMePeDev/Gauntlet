"""Reconcile a feature's linked GitHub issue with the repository. See docs/ENGINE.md.

`reconcile` reads the issue once, compares it with what the repository says
it should be (`desired_issue`) and sends only the writes that differ, so it
is idempotent: whatever failed or changed before, one run brings the issue
in line, and a second run sends nothing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from gauntlet.github import PHASE_LABEL_PREFIX, GhClient
from gauntlet.layout import SPECS_DIR
from gauntlet.state import FeatureState

BLOCK_START = "<!-- gauntlet:start -->"
BLOCK_END = "<!-- gauntlet:end -->"
BLOCK_SEPARATOR = "\n\n---\n\n"
PLAN_MARKER = "<!-- gauntlet:plan -->"

# A marker counts only alone on its own line, so a document that merely
# mentions one (e.g. inside backticks) cannot open or close the block.
_START_LINE = re.compile(r"^" + re.escape(BLOCK_START) + r"[ \t]*$", re.MULTILINE)
_END_LINE = re.compile(r"^" + re.escape(BLOCK_END) + r"[ \t]*$", re.MULTILINE)
_CHECKBOX = re.compile(r"^\s*- \[[ xX]\]")
_BOLD_TITLE = re.compile(r"^(\s*- \[[ xX]\] \*\*.+?\*\*)")


@dataclass(frozen=True)
class DesiredIssue:
    label: str
    closed: bool
    block: str
    plan_comment: str | None


@dataclass
class ReconcileResult:
    writes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def phase_label(phase: str | None) -> str:
    return f"{PHASE_LABEL_PREFIX}{phase}"


def normalize(body: str) -> str:
    """The form bodies are compared in: GitHub drops trailing newlines and may send CRLF."""
    return body.replace("\r\n", "\n").rstrip()


def _guard_marker_lines(text: str) -> str:
    """Wrap content lines that are exactly a marker in backticks, so they stay inert."""
    lines = text.splitlines()
    return "\n".join(f"`{line.strip()}`" if line.strip() in (BLOCK_START, BLOCK_END) else line for line in lines)


def task_mirror(tasks_text: str) -> list[str]:
    """One line per task: its checkbox and bold title, or its whole first line without one."""
    mirror = []
    for line in tasks_text.splitlines():
        if not _CHECKBOX.match(line):
            continue
        title = _BOLD_TITLE.match(line)
        mirror.append((title[1] if title else line).strip())
    return mirror


def block_content(root: Path, feature: FeatureState) -> str:
    """The text the Gauntlet block holds: spec.md, plus the task mirror once tasks are approved."""
    docs = root / SPECS_DIR / feature.feature_id
    spec_path = docs / "spec.md"
    content = spec_path.read_text(encoding="utf-8").rstrip() if spec_path.exists() else ""
    tasks_artifact = feature.artifacts.get("tasks")
    tasks_path = docs / "tasks.md"
    if tasks_artifact is not None and tasks_artifact.approved and tasks_path.exists():
        mirror = task_mirror(tasks_path.read_text(encoding="utf-8"))
        content += "\n\n## Tasks\n\n" + "\n".join(mirror)
    return _guard_marker_lines(content)


def render_block(content: str) -> str:
    return f"{BLOCK_START}\n{content.rstrip()}\n{BLOCK_END}"


def merge_block(existing: str, content: str) -> tuple[str, str | None]:
    """`existing` with its Gauntlet block set to `content`, plus a warning if markers were damaged.

    Text outside the block is returned byte-for-byte. Without markers the
    block is appended below the existing text after a horizontal rule (or is
    the whole body when there is none). Damaged markers (one missing,
    duplicated or out of order) are never guessed at: the last well-formed
    pair at the end of the body is reused if there is one — which is what a
    previous damaged-marker sync appended — otherwise a fresh block is
    appended; either way the damaged text is left for a person to clean up.
    """
    block = render_block(content)
    starts = list(_START_LINE.finditer(existing))
    ends = list(_END_LINE.finditer(existing))
    if not starts and not ends:
        if not existing.strip():
            return block, None
        return existing + BLOCK_SEPARATOR + block, None
    if len(starts) == 1 and len(ends) == 1 and starts[0].start() < ends[0].start():
        return existing[: starts[0].start()] + block + existing[ends[0].end():], None
    warning = "its Gauntlet block markers are damaged (missing, duplicated or out of order); "
    last_start, last_end = (starts[-1] if starts else None), (ends[-1] if ends else None)
    if last_start and last_end and last_start.start() < last_end.start() and not existing[last_end.end():].strip():
        return (
            existing[: last_start.start()] + block + existing[last_end.end():],
            warning + "updated the last complete block and left the rest for a person to clean up",
        )
    return existing + BLOCK_SEPARATOR + block, warning + "appended a fresh block below them"


def plan_comment(root: Path, feature: FeatureState) -> str | None:
    """The plan comment's body once `planned` is approved, else None (post nothing)."""
    planned = feature.artifacts.get("planned")
    plan_path = root / SPECS_DIR / feature.feature_id / "plan.md"
    if planned is None or not planned.approved or not plan_path.exists():
        return None
    return f"{PLAN_MARKER}\n{plan_path.read_text(encoding='utf-8').rstrip()}"


def is_plan_comment(body: str) -> bool:
    lines = body.replace("\r\n", "\n").split("\n", 1)
    return lines[0].strip() == PLAN_MARKER


def desired_issue(root: Path, feature: FeatureState) -> DesiredIssue:
    return DesiredIssue(
        label=phase_label(feature.phase),
        closed=feature.phase == "done",
        block=block_content(root, feature),
        plan_comment=plan_comment(root, feature),
    )


def reconcile(client: GhClient, root: Path, feature: FeatureState) -> ReconcileResult:
    """Bring `feature.issue` in line with the repository; one line per write sent."""
    ref = feature.issue
    if ref is None:
        raise ValueError(f"'{feature.feature_id}' is not linked to an issue")
    desired = desired_issue(root, feature)
    issue = client.view_issue(ref)
    result = ReconcileResult()
    writes = result.writes

    current_body = issue.get("body") or ""
    new_body, warning = merge_block(current_body, desired.block)
    if warning:
        result.warnings.append(f"{ref}: {warning}")
    if normalize(new_body) != normalize(current_body):
        client.edit_body(ref, new_body)
        writes.append(f"{ref}: body block updated")

    current_phase_labels = [name for name in issue["labels"] if name.startswith(PHASE_LABEL_PREFIX)]
    add = [] if desired.label in current_phase_labels else [desired.label]
    remove = [name for name in current_phase_labels if name != desired.label]
    if add or remove:
        if add:
            client.ensure_labels(ref.repo, add)
        client.set_labels(ref, add, remove)
        writes.append(f"{ref}: label {desired.label}" + (f" (removed {', '.join(remove)})" if remove else ""))

    if desired.plan_comment is not None:
        existing = [c for c in client.issue_comments(ref) if is_plan_comment(c["body"])]
        if not existing:
            client.create_comment(ref, desired.plan_comment)
            writes.append(f"{ref}: plan comment posted")
        elif normalize(existing[0]["body"]) != normalize(desired.plan_comment):
            client.edit_comment(ref.repo, existing[0]["id"], desired.plan_comment)
            writes.append(f"{ref}: plan comment updated")

    is_closed = issue["state"].upper() == "CLOSED"
    if desired.closed and not is_closed:
        client.close(ref)
        writes.append(f"{ref}: closed as completed")
    elif not desired.closed and is_closed:
        client.reopen(ref)
        writes.append(f"{ref}: reopened")

    return result
