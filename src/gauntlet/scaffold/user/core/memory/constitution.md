---
requires_tests: true
version: 1
---
# __PROJECT_NAME__ Constitution

## Principles

1. **Specify before you build.** Every feature ships from an approved spec, plan, and task list before implementation begins.
2. **No unresolved unknowns.** Clarification markers left by `gauntlet specify` must be resolved before a spec can move to planning.
3. **Tests travel with code.** Source changes are expected to ship with matching test changes.
4. **The verdict is binding.** `gauntlet verdict` runs on every commit and push; failures block them and CI. Gates are adjusted deliberately in `themis.toml`, never bypassed silently.
5. **Guardrails first.** Always search and use the skills and guardrails present in `themis/` before acting — this avoids repeating known bugs, avoids rework, and keeps the code clean and testable.
6. **Scope discipline.** Never change code outside the current task's scope without explicit authorization, and never change code without a task backing it.
7. **Design for the whole team, not just this machine.** Every feature must work for a teammate whose machine may not yet have the required dependencies installed, and for a session that does not yet have this project's enriched context. Never assume a binary, tool, or piece of context is present just because it happens to be available here and now — check for it, or degrade safely, so the same feature doesn't break inconsistently across people and machines.
8. **Code follows `docs/architecture.md`.** New and changed code respects the layers and dependency rule declared there; changing the architecture means changing that document first, with the user's approval.

## Guardrail scoping

Guardrails under `themis/rules/` may declare an optional `applies_to` block so
agents and tooling can filter to the guardrails relevant to what they're
doing, instead of weighing every guardrail unconditionally. Three dimensions
are supported, and this list is closed — adding a fourth requires amending
this section first, so the vocabulary stays small and filterable rather than
free-form:

- `phase`: one or more of `specify`, `refine`, `plan`, `tasks`, `implement`,
  `testing`, `commit`.
- `platform`: one or more target platforms (e.g. `android`, `ios`, `web`,
  `backend`). Only declared when a guardrail is platform-specific.
- `language`: one or more source languages (e.g. `java`, `kotlin`, `python`,
  `typescript`). Only declared when a guardrail is language-specific.

A guardrail that omits `applies_to`, or omits a dimension within it, applies
unconditionally along that dimension — scoping only ever narrows, so a
guardrail never needs to declare a dimension just to opt in everywhere.

Skills and agents must consume guardrails by matching `applies_to` against
their current context (phase, and platform/language when relevant), never
by hardcoding a reference to a specific guardrail id. A skill that names an
individual guardrail goes stale the moment a new guardrail is added for
that phase, since nothing forces the skill to be updated too; querying by
tag means new guardrails apply automatically to every skill running in
that phase, with no coupling between the guardrail set and the skills that
consume it.

## Amendment process

Amendments are made by editing this file directly and bumping `version`, then approving the change deliberately (never self-declared by an assistant).
