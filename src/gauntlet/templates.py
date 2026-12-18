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


def _blockquote(text: str) -> str:
    lines = text.replace("\r\n", "\n").rstrip().splitlines() or ["(the issue has no description)"]
    return "\n".join(f"> {line}" if line.strip() else ">" for line in lines)


def render_spec_from_issue(feature_id: str, ref: str, title: str, body: str) -> str:
    """A spec started from an existing issue: its title as Summary, its body quoted.

    The body is blockquoted under `## Source issue` so its own headings and
    checkboxes stay inert; every other section keeps its clarification
    marker, so `refine` drives turning the issue into a real spec.
    """
    return f"""# Feature Specification: {feature_id}

**Status:** draft
**Created from:** `gauntlet specify --from-issue {ref}`

## Summary

{title.strip()}

Imported from {ref}.

## User Scenarios

- {_CLARIFY}: primary user scenario not yet described]

## Functional Requirements

- {_CLARIFY}: functional requirements not yet described]

## Out of Scope

- {_CLARIFY}: out-of-scope items not yet described]

## Open Questions

- {_CLARIFY}: list open questions here; `gauntlet refine {feature_id}` will refuse to approve while any remain]

## Source issue

{_blockquote(body)}
"""


def render_plan(feature_id: str) -> str:
    return f"""# Implementation Plan: {feature_id}

**Depends on:** `specs/{feature_id}/spec.md` (must be refined and approved)

## Approach

{_CLARIFY}: describe the technical approach]

## Architecture fit

{_CLARIFY}: which layer of docs/architecture.md each new or changed module belongs to, the dependencies it adds, and any exception]

## Flows affected

{_CLARIFY}: the toth/ flow documents this change reads, maps or changes; "not mapped yet" for a flow with no document, which gets a mapping task before any task that changes it; "none" when no existing flow is touched]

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
