# Guardrail: Flag unusually large diffs

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Warn when a single change touches an unusually large number of lines
(roughly 400+); consider splitting it into smaller, reviewable changes.

## Rationale

Large diffs are harder to review and more likely to hide bugs.

## Enforcement

Soft instruction only — no automated check runs this.
