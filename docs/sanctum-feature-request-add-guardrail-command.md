# Feature request for Sanctum: a command to create a guardrail

## Current state

There is no command anywhere in this ecosystem that creates a guardrail.
`.claude/commands/themis-specify.md` already assumes one exists — it tells
an agent to check `themis/` for relevant guardrails "see `sanctum mimir
add-guardrail`/`add-skill`" — but no such subcommand is implemented; it
reads as a placeholder reference to a command that was planned but never
built. Today, adding a guardrail to a project is entirely manual: an agent
or human has to know and correctly apply the schema and conventions
documented in Gauntlet's `themis/README.md` by hand.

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
that produces drift over time (see
`docs/sanctum-handoff-install-script.md` for a concrete case where manual,
undocumented-in-tooling seeding already went stale). A command that
scaffolds a new guardrail — prompting for id, description, kind, params,
and `applies_to`, then generating both files pre-filled and correctly
named — would make the convention self-enforcing instead of
memory-dependent, and would remove one more place where a future session
(with no memory of why these conventions exist) could get it wrong.

## Why this belongs to Sanctum, not Gauntlet

Gauntlet's own CLI is a placeholder (`src/gauntlet/cli.py`); it is
Install+Settlement-only and does not own the spec-driven-development
engine. The command this request describes is exactly the shape of
`sanctum mimir`'s existing responsibilities (`add-guardrail`/`add-skill`
are already referenced as its subcommands elsewhere), so it belongs in
Sanctum's CLI, not something to build inside Gauntlet.

## What's being requested

A command — e.g. `themis add-guardrail <id>` (with the `GR-`
prefix either required as part of `<id>` or applied automatically if
omitted) — that:

1. Creates `themis/rules/GR-<id>.yaml` with the correct schema, prompting
   for (or accepting as flags) `description`, `kind`,
   `default_strictness`, `applies_to` (phase/platform/language, all
   optional), and `params`. Note: `themis/rules/builtin/` is reserved for
   Sanctum-synced built-ins — a project-authored guardrail belongs in
   `themis/rules/` directly, one level up, so the installer's refresh of
   `builtin/` never touches it.
2. Creates the paired `themis/rules/GR-<id>.md` with the Status /
   Guardrail / Rationale / Enforcement structure, prefilled with whatever
   was provided and placeholders for the rest.
3. Refuses to create a guardrail whose id doesn't start with `GR-`, or
   auto-prefixes it, rather than silently allowing an inconsistent id.
4. Validates `applies_to` against the closed vocabulary in
   `core/memory/constitution.md` and fails clearly if a new dimension is
   used without that section being amended first.
