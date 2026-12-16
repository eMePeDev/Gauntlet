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
