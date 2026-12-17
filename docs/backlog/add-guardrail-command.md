# Backlog: a command to create a guardrail

Gauntlet's own backlog item (moved from `docs/sanctum-feature-request-*`
on 2026-12-16, when Gauntlet took ownership of its scaffolding — see the
constitution, principle 8). Not specified yet: it starts as a feature via
`gauntlet specify` when picked up.

## Current state

There is no command that creates a guardrail. (The `.claude/commands`
wrappers used to point at a nonexistent `add-guardrail`/`add-skill`; the
`init` feature removed those references.) Today, adding a guardrail to a project is entirely manual: an agent
or human has to know and correctly apply the schema and conventions
documented in Gauntlet's `themis/README.md` by hand.

Since 2026-12-17 the `add-guardrail` skill (feature `agent-skills`,
shipped by `gauntlet init`) walks an agent through these conventions; a
command would still make them mechanical rather than read-and-follow.

## Why this matters

Guardrails in this harness follow a specific, and growing, set of
conventions:

- a paired `rules/builtin/GR-<id>.yaml` (machine-readable) and `GR-<id>.md`
  (human-readable) file, sharing the same `GR-`-prefixed id;
- the `.yaml` schema (`id`, `description`, `kind`, `default_strictness`,
  optional `applies_to`, `params`);
- the `.md` schema (Status, Guardrail, Rationale, Enforcement sections);
- `applies_to`'s closed vocabulary (`phase`, `platform`, `language`) as
  defined in `core/memory/constitution.md`'s "Guardrail scoping" section;
- cross-references between guardrails must use the full `GR-<id>` form.

Every one of these is currently enforced only by an agent remembering to
read the docs and follow them by hand — which is exactly the kind of gap
that produces drift over time. A command that
scaffolds a new guardrail — prompting for id, description, kind, params,
and `applies_to`, then generating both files pre-filled and correctly
named — would make the convention self-enforcing instead of
memory-dependent, and would remove one more place where a future session
(with no memory of why these conventions exist) could get it wrong.

## What's being requested

A command — e.g. `gauntlet add-guardrail <id>` (with the `GR-`
prefix either required as part of `<id>` or applied automatically if
omitted) — that:

1. Creates `themis/rules/GR-<id>.yaml` with the correct schema, prompting
   for (or accepting as flags) `description`, `kind`,
   `default_strictness`, `applies_to` (phase/platform/language, all
   optional), and `params`. Note: `themis/rules/builtin/` is reserved for
   the built-ins `gauntlet init` refreshes — a project-authored guardrail
   belongs in `themis/rules/` directly, one level up, so `init` never
   touches it.
2. Creates the paired `themis/rules/GR-<id>.md` with the Status /
   Guardrail / Rationale / Enforcement structure, prefilled with whatever
   was provided and placeholders for the rest.
3. Refuses to create a guardrail whose id doesn't start with `GR-`, or
   auto-prefixes it, rather than silently allowing an inconsistent id.
4. Validates `applies_to` against the closed vocabulary in
   `core/memory/constitution.md` and fails clearly if a new dimension is
   used without that section being amended first.
