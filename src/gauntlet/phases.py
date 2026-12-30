"""Spec-driven-development phase commands. See docs/ENGINE.md for the contract."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from gauntlet.gates import _run_git
from gauntlet.github import IssueRef
from gauntlet.layout import SPECS_DIR
from gauntlet.state import DOCUMENT_OF_PHASE, PHASE_OF_NAME, ProjectState, utc_now
from gauntlet.templates import (
    CLARIFY_MARKER,
    render_plan,
    render_spec,
    render_spec_from_issue,
    render_tasks,
    write_artifact,
)
from gauntlet.verdict import format_result, run_verdict, verdict_passed


def run_specify(root: Path, feature_id: str, description: str) -> Path:
    content = render_spec(feature_id, description)
    path = root / SPECS_DIR / feature_id / "spec.md"
    write_artifact(path, content)
    ProjectState.load(root).record_artifact(feature_id, "specify", content)
    return path


def run_specify_from_issue(root: Path, feature_id: str, ref: IssueRef, title: str, body: str) -> Path:
    """Write spec.md from an issue and link the feature to it. Never overwrites a spec."""
    path = root / SPECS_DIR / feature_id / "spec.md"
    if path.exists():
        raise FileExistsError(f"{path.relative_to(root)} already exists — importing never overwrites a spec.")
    content = render_spec_from_issue(feature_id, str(ref), title, body)
    write_artifact(path, content)
    state = ProjectState.load(root)
    state.record_artifact(feature_id, "specify", content)
    state.features[feature_id].issue = ref
    state.save()
    return path


def run_refine(root: Path, feature_id: str) -> tuple[list[str], Path]:
    path = root / SPECS_DIR / feature_id / "spec.md"
    if not path.exists():
        raise FileNotFoundError(
            f"No spec found for '{feature_id}' — run `gauntlet specify {feature_id}` first."
        )
    content = path.read_text(encoding="utf-8")
    remaining = [line.strip() for line in content.splitlines() if CLARIFY_MARKER in line]
    ProjectState.load(root).record_artifact(feature_id, "refined", content)
    return remaining, path


class ApprovalError(ValueError):
    """A document that cannot be approved; nothing was recorded."""


def _document(root: Path, feature_id: str, phase: str) -> str:
    path = root / SPECS_DIR / feature_id / DOCUMENT_OF_PHASE[phase]
    if not path.exists():
        raise ApprovalError(f"{path.relative_to(root)} does not exist, so it cannot be approved.")
    return path.read_text(encoding="utf-8")


def _approver(root: Path) -> str | None:
    return (_run_git(root, ["config", "user.name"]) or "").strip() or None


def run_approve(root: Path, feature_id: str, phase: str, via: str) -> None:
    """Approve the phase's document as it is on disk. Loads and saves the state itself."""
    document = _document(root, feature_id, phase)
    ProjectState.load(root).approve(feature_id, phase, document, by=_approver(root), via=via)


def run_reapprove(root: Path, feature_id: str, name: str, via: str) -> Path:
    """Approve the current text of an already approved document; the phase stays and nothing is generated."""
    phase = PHASE_OF_NAME.get(name)
    if phase is None:
        raise ApprovalError(f"Unknown document '{name}' — use one of: {', '.join(PHASE_OF_NAME)}.")
    state = ProjectState.load(root)
    if not state.is_approved(feature_id, phase):
        raise ApprovalError(f"The {name} of '{feature_id}' was never approved, so there is nothing to approve again.")
    document = _document(root, feature_id, phase)
    path = Path(SPECS_DIR) / feature_id / DOCUMENT_OF_PHASE[phase]
    if CLARIFY_MARKER in document:
        raise ApprovalError(f"{path} still has unresolved clarification markers.")
    state.approve(feature_id, phase, document, by=_approver(root), via=via)
    return path


def run_plan(root: Path, feature_id: str) -> Path:
    content = render_plan(feature_id)
    path = root / SPECS_DIR / feature_id / "plan.md"
    write_artifact(path, content)
    ProjectState.load(root).record_artifact(feature_id, "planned", content)
    return path


def run_tasks(root: Path, feature_id: str) -> Path:
    content = render_tasks(feature_id)
    path = root / SPECS_DIR / feature_id / "tasks.md"
    write_artifact(path, content)
    ProjectState.load(root).record_artifact(feature_id, "tasks", content)
    return path


def run_implement(root: Path, feature_id: str) -> None:
    state = ProjectState.load(root)
    feature = state.features[feature_id]
    feature.phase = "implement"
    feature.done_at = None  # a done feature may be reopened
    state.save()


def unchecked_tasks(root: Path, feature_id: str) -> list[str] | None:
    """Every still-unchecked `- [ ]` line of the feature's tasks.md, or None if it has none."""
    path = root / SPECS_DIR / feature_id / "tasks.md"
    if not path.exists():
        return None
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
            if line.lstrip().startswith("- [ ]")]


def run_done(root: Path, feature_id: str) -> list[str]:
    """Move a feature from `implement` to `done`, the last phase.

    Returns the reasons it was refused (state untouched), or `[]` once the
    feature is `done`: every task checked and `gauntlet verdict --stage ci`
    passing on this repository's current range.
    """
    state = ProjectState.load(root)
    feature = state.features.get(feature_id)
    if feature is None or feature.phase != "implement":
        current = feature.phase if feature else "not specified"
        return [
            f"'{feature_id}' is not in the implement phase (current: {current}) — "
            f"run `gauntlet approve {feature_id}` first."
        ]
    unchecked = unchecked_tasks(root, feature_id)
    if unchecked is None:
        return [f"No tasks.md found for '{feature_id}' — run `gauntlet tasks {feature_id}` first."]
    if unchecked:
        return [f"{len(unchecked)} task(s) still unchecked in specs/{feature_id}/tasks.md:"] + [
            f"  {line}" for line in unchecked
        ]
    results = run_verdict(root, "ci")
    if not verdict_passed(results):
        # Whole results, not lines: a message can span several (a failed check's output).
        blocking = [format_result(result) for result in results if result.blocking]
        return ["`gauntlet verdict --stage ci` does not pass:"] + [
            f"  {line}" for text in blocking for line in text.splitlines()
        ]
    feature.phase = "done"
    feature.done_at = utc_now()
    state.save()
    return []


FETCH_TIMEOUT_SECONDS = 30


@dataclass
class RepoSync:
    """Whether the project's branch is behind its upstream.

    `status` is "ok", "behind" or "skipped"; `reason` says why a check was
    skipped; `behind` counts the upstream's commits missing here.
    """

    status: str
    branch: str = ""
    upstream: str = ""
    behind: int = 0
    reason: str = ""


def _fetch_env() -> dict:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"  # never wait for a password
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    return env


def check_repo_up_to_date(root: Path) -> RepoSync:
    """Fetch the current branch's upstream and report whether the branch is behind it.

    Never blocks on its own: anything that prevents the check (no git
    repository, no upstream, a failed or slow fetch) is reported as skipped.
    """
    if (_run_git(root, ["rev-parse", "--is-inside-work-tree"]) or "").strip() != "true":
        return RepoSync("skipped", reason="not a git repository")
    branch = (_run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"]) or "").strip()
    upstream = (_run_git(root, ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"]) or "").strip()
    if not upstream:
        return RepoSync("skipped", branch=branch, reason=f"branch {branch or 'HEAD'} has no upstream")
    if _run_git(root, ["fetch", "--quiet"], env=_fetch_env(), timeout=FETCH_TIMEOUT_SECONDS) is None:
        return RepoSync("skipped", branch=branch, upstream=upstream, reason=f"could not fetch {upstream}")
    count = (_run_git(root, ["rev-list", "--count", "HEAD..@{u}"]) or "").strip()
    if not count.isdigit():
        return RepoSync("skipped", branch=branch, upstream=upstream, reason=f"could not compare with {upstream}")
    behind = int(count)
    return RepoSync("behind" if behind else "ok", branch=branch, upstream=upstream, behind=behind)
