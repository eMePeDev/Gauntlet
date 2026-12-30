"""Phase state machine for the project this CLI is run against.

State lives at ``core/state.json``. It tracks, per feature, which phase
artifacts have been generated and which have been explicitly approved —
approval is a deliberate action, never inferred from generation. See
docs/ENGINE.md for the full contract (JSON schema, phase order).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from gauntlet.github import IssueRef
from gauntlet.layout import CORE_DIR

PHASE_ORDER = ["specify", "refined", "planned", "tasks", "implement", "done"]

# The command that approves a given phase — not always the phase's own name
# ("tasks" is approved by running `approve`, not `tasks` again).
APPROVAL_COMMAND = {"refined": "refined", "planned": "planned", "tasks": "approve"}

# The document each approval is about, and the name it goes by in `gauntlet reapprove`.
DOCUMENT_OF_PHASE = {"refined": "spec.md", "planned": "plan.md", "tasks": "tasks.md"}
PHASE_OF_NAME = {"spec": "refined", "plan": "planned", "tasks": "tasks"}

STATE_FILE = "state.json"

_CHECKED_BOX = re.compile(r"^(\s*- )\[[xX]\]", re.MULTILINE)


def utc_now() -> str:
    """The current time as every timestamp in state.json is written: UTC ISO-8601, to the second."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _present(**values: str | None) -> dict:
    """Only the values that are set: an absent timestamp is never written, so older files stay as they were."""
    return {key: value for key, value in values.items() if value is not None}


def _hash_content(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def approval_hash(phase: str, content: str) -> str:
    """What an approval stands for: the document's text, whatever tasks are checked off in it."""
    if phase == "tasks":
        content = _CHECKED_BOX.sub(r"\1[ ]", content)
    return _hash_content(content)


@dataclass
class ArtifactState:
    hash: str
    approved: bool = False
    generated_at: str | None = None
    approved_at: str | None = None
    approved_hash: str | None = None  # None on an approval older than this field
    approved_by: str | None = None  # git's user.name; never the e-mail, this file may be public
    approved_via: str | None = None  # "terminal" or "non-interactive"
    reapproved_at: str | None = None  # `approved_at` stays: it says when the phase ended

    def to_dict(self) -> dict:
        return {
            "hash": self.hash,
            "approved": self.approved,
            **_present(
                generated_at=self.generated_at,
                approved_at=self.approved_at,
                approved_hash=self.approved_hash,
                approved_by=self.approved_by,
                approved_via=self.approved_via,
                reapproved_at=self.reapproved_at,
            ),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ArtifactState":
        return cls(
            hash=data["hash"],
            approved=data.get("approved", False),
            generated_at=data.get("generated_at"),
            approved_at=data.get("approved_at"),
            approved_hash=data.get("approved_hash"),
            approved_by=data.get("approved_by"),
            approved_via=data.get("approved_via"),
            reapproved_at=data.get("reapproved_at"),
        )


@dataclass
class FeatureState:
    feature_id: str
    phase: str | None = None
    artifacts: dict[str, ArtifactState] = field(default_factory=dict)
    modules: list[str] = field(default_factory=list)
    issue: IssueRef | None = None
    started_at: str | None = None
    done_at: str | None = None

    def to_dict(self) -> dict:
        data = {
            "phase": self.phase,
            "artifacts": {k: v.to_dict() for k, v in self.artifacts.items()},
            "modules": self.modules,
        }
        if self.issue is not None:  # absent = not linked; keeps unlinked state files unchanged
            data["issue"] = self.issue.to_dict()
        data.update(_present(started_at=self.started_at, done_at=self.done_at))
        return data

    @classmethod
    def from_dict(cls, feature_id: str, data: dict) -> "FeatureState":
        artifacts = {k: ArtifactState.from_dict(v) for k, v in data.get("artifacts", {}).items()}
        return cls(
            feature_id=feature_id,
            phase=data.get("phase"),
            artifacts=artifacts,
            modules=list(data.get("modules", [])),
            issue=IssueRef.from_dict(data["issue"]) if data.get("issue") else None,
            started_at=data.get("started_at"),
            done_at=data.get("done_at"),
        )


@dataclass
class ProjectState:
    root: Path
    charter: ArtifactState | None = None
    features: dict[str, FeatureState] = field(default_factory=dict)

    @property
    def state_path(self) -> Path:
        return self.root / CORE_DIR / STATE_FILE

    @classmethod
    def load(cls, root: Path) -> "ProjectState":
        path = root / CORE_DIR / STATE_FILE
        if not path.exists():
            return cls(root=root)
        return cls.parse(root, path.read_text(encoding="utf-8"))

    @classmethod
    def parse(cls, root: Path, text: str) -> "ProjectState":
        """The state written in `text`, which may be an older version of the file."""
        data = json.loads(text)
        charter = ArtifactState.from_dict(data["charter"]) if data.get("charter") else None
        features = {
            fid: FeatureState.from_dict(fid, fdata) for fid, fdata in data.get("features", {}).items()
        }
        return cls(root=root, charter=charter, features=features)

    def save(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "charter": self.charter.to_dict() if self.charter else None,
            "features": {fid: f.to_dict() for fid, f in self.features.items()},
        }
        self.state_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def feature_for_issue(self, ref: IssueRef) -> str | None:
        """The feature already linked to `ref`, if any."""
        for fid, feature in self.features.items():
            if feature.issue == ref:
                return fid
        return None

    def record_artifact(self, feature_id: str, phase: str, content: str) -> None:
        now = utc_now()
        # Only a feature new to the state starts now: re-running `specify` never moves its start,
        # and a feature older than timestamps keeps none rather than getting a wrong one.
        feature = self.features.setdefault(feature_id, FeatureState(feature_id=feature_id, started_at=now))
        feature.artifacts[phase] = ArtifactState(hash=_hash_content(content), generated_at=now)
        feature.phase = phase
        feature.done_at = None
        self.save()

    def approve(
        self, feature_id: str, phase: str, document: str, *, by: str | None = None, via: str | None = None
    ) -> None:
        """Approve `document`, the phase's text as it is now. Approving again only renews what was approved."""
        artifact = self.features[feature_id].artifacts[phase]
        if artifact.approved:
            artifact.reapproved_at = utc_now()
        else:
            artifact.approved = True
            artifact.approved_at = utc_now()
        artifact.approved_hash = approval_hash(phase, document)
        artifact.approved_by = by
        artifact.approved_via = via
        self.save()

    def is_approved(self, feature_id: str, phase: str) -> bool:
        feature = self.features.get(feature_id)
        if feature is None:
            return False
        artifact = feature.artifacts.get(phase)
        return artifact is not None and artifact.approved

    def previous_phase(self, phase: str) -> str | None:
        index = PHASE_ORDER.index(phase)
        return PHASE_ORDER[index - 1] if index > 0 else None

    def can_start(self, feature_id: str, phase: str) -> tuple[bool, str]:
        previous = self.previous_phase(phase)
        if previous is None:
            return True, ""
        if self.is_approved(feature_id, previous):
            return True, ""
        command = APPROVAL_COMMAND.get(previous, previous)
        return False, f"Run `gauntlet {command} {feature_id}` first."
