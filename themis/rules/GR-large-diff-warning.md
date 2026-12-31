# Guardrail: Flag unusually large diffs

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Warn when a single change touches an unusually large number of lines
(roughly 400+); consider splitting it into smaller, reviewable changes.

## Rationale

Large diffs are harder to review and more likely to hide bugs.

## Enforcement

`gauntlet verdict` checks it (kind `diff_size_limit`) and prints `WARN`:
`soft`, so it blocks nothing. On push it counts every commit together.
