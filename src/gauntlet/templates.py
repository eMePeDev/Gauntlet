"""Markdown templates for generated spec-driven-development artifacts.

Plain string formatting, not a templating engine — every template here is
just feature-id/description substitution with no loops or conditionals.
See docs/ENGINE.md for the exact contract these must match.
"""

from __future__ import annotations

from pathlib import Path

CLARIFY_MARKER = "[NEEDS CLARIFICATION"
_CLARIFY = CLARIFY_MARKER


def write_artifact(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def render_spec(feature_id: str, description: str) -> str:
    summary = description or f"{_CLARIFY}: describe this feature]"
    return f"""# Feature Specification: {feature_id}

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

{summary}

## User Scenarios

- {_CLARIFY}: primary user scenario not yet described]

## Functional Requirements

- {_CLARIFY}: functional requirements not yet described]

## Out of Scope

- {_CLARIFY}: out-of-scope items not yet described]

## Open Questions

- {_CLARIFY}: list open questions here; `gauntlet refine {feature_id}` will refuse to approve while any remain]
"""


def render_plan(feature_id: str) -> str:
    return f"""# Implementation Plan: {feature_id}

**Depends on:** `specs/{feature_id}/spec.md` (must be refined and approved)

## Approach

{_CLARIFY}: describe the technical approach]

## Affected areas

{_CLARIFY}: list files/modules this touches]

## Risks

{_CLARIFY}: list risks and mitigations]
"""


def render_tasks(feature_id: str) -> str:
    return f"""# Tasks: {feature_id}

Generated from `specs/{feature_id}/plan.md`. Check off tasks as you
implement them — `gauntlet verdict` checks these boxes against your diff.

- [ ] {_CLARIFY}: break the plan into concrete, checkable tasks]
"""
