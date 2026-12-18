# Guardrail: Imports follow the declared layers

**Status:** Applies to this repository's Python package (`src/gauntlet/`), in the plan and implement phases; checked on every commit and push.

## Guardrail

`docs/architecture.md` declares three layers — base, command and cli —
and that dependencies point down. No line a change adds may make a base
module import a command module or `cli`, or a command module import
`cli`. A new module is added to the layer table in `docs/architecture.md`
and to this rule's `layers` in the same change; a module in neither is
not checked.

## Rationale

Gauntlet's base modules (state, config, rules, templates, layout,
github, boundaries) are what every command builds on and what adopting
projects' data flows through; keeping them free of command and CLI
imports keeps them testable in isolation and avoids import cycles as
commands grow. The rule was verified to hold on 2026-12-18 before it was
made hard, and the harness should obey the same architecture discipline
it ships to adopting projects.

## Enforcement

Hard, evaluated by `gauntlet verdict` (kind `import_boundaries`): a
forbidden import on an added line blocks the commit or push with
`<file>:<line>: <layer> imports <layer> (<line>)`. Pattern-based and
limited to added lines (see `docs/ENGINE.md`); placement and duplication
are reviewed with the `architecture-review` skill, per
`GR-no-quality-drift`.
