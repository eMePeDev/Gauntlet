"""Reconcile a feature's linked GitHub issue with the repository. See docs/ENGINE.md.

`reconcile` reads the issue once, compares it with what the repository says
it should be (`desired_issue`) and sends only the writes that differ, so it
is idempotent: whatever failed or changed before, one run brings the issue
in line, and a second run sends nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from gauntlet.github import PHASE_LABEL_PREFIX, GhClient
from gauntlet.state import FeatureState


@dataclass(frozen=True)
class DesiredIssue:
    label: str
    closed: bool


def phase_label(phase: str | None) -> str:
    return f"{PHASE_LABEL_PREFIX}{phase}"


def desired_issue(root: Path, feature: FeatureState) -> DesiredIssue:
    return DesiredIssue(label=phase_label(feature.phase), closed=feature.phase == "done")


def reconcile(client: GhClient, root: Path, feature: FeatureState) -> list[str]:
    """Bring `feature.issue` in line with the repository; one line per write sent."""
    ref = feature.issue
    if ref is None:
        raise ValueError(f"'{feature.feature_id}' is not linked to an issue")
    desired = desired_issue(root, feature)
    issue = client.view_issue(ref)
    writes: list[str] = []

    current_phase_labels = [name for name in issue["labels"] if name.startswith(PHASE_LABEL_PREFIX)]
    add = [] if desired.label in current_phase_labels else [desired.label]
    remove = [name for name in current_phase_labels if name != desired.label]
    if add or remove:
        if add:
            client.ensure_labels(ref.repo, add)
        client.set_labels(ref, add, remove)
        writes.append(f"{ref}: label {desired.label}" + (f" (removed {', '.join(remove)})" if remove else ""))

    is_closed = issue["state"].upper() == "CLOSED"
    if desired.closed and not is_closed:
        client.close(ref)
        writes.append(f"{ref}: closed as completed")
    elif not desired.closed and is_closed:
        client.reopen(ref)
        writes.append(f"{ref}: reopened")

    return writes
