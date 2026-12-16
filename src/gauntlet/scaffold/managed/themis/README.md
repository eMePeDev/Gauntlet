# themis/

Guardrails for this harness: standing instructions that steer an agent
(or a human) away from known failure modes during spec-driven development.
Each guardrail exists in two paired files, alongside each other, that
share the same id: `rules/<id>.yaml` — the machine-readable definition
(what it checks, how strict it is by default, when it applies) — and
`rules/<id>.md` — the human-readable version (the guardrail in prose, why
it exists, how it's enforced today). Sanctum's own built-in guardrails
are the one exception: their `.yaml` sits in `rules/builtin/` instead
(always re-synced by `scripts/install.sh`, never hand-edited), while
their `.md` sits in `rules/` alongside every project-authored guardrail's.

Read the `.md` file to understand a guardrail; read the `.yaml` file to
know exactly what an agent or the (future) verdict engine will evaluate.

## The YAML schema

```yaml
id: GR-verify-before-done
description: "One-line summary shown wherever the guardrail is listed."
kind: completion_verification_required   # what checker this maps to
default_strictness: soft                 # soft | hard, once enforcement exists
applies_to:
  phase: [implement, testing]            # optional — see below
params:
  require_test_run: true                 # kind-specific configuration
```

- `id` / `description` / `kind` / `default_strictness` / `params` are
  unchanged from the original schema — `params` is free-form and
  interpreted according to `kind`.
- `applies_to` is the scoping block: it tells an agent or tool *when* a
  guardrail is relevant, so guardrails can be filtered instead of every
  one being weighed unconditionally on every action.

## Guardrail scoping (`applies_to`)

Three dimensions are supported, and the list is closed on purpose — the
full definition and rationale live in `core/memory/constitution.md`
("Guardrail scoping" section), which is the source of truth if this ever
drifts out of sync:

| Dimension  | Meaning                          | Example values                                  |
|------------|-----------------------------------|--------------------------------------------------|
| `phase`    | lifecycle phase it applies during | `specify`, `refine`, `plan`, `tasks`, `implement`, `testing`, `commit` |
| `platform` | target platform, if restricted    | `android`, `ios`, `web`, `backend`                |
| `language` | source language, if restricted    | `java`, `kotlin`, `python`, `typescript`          |

**Omitting a dimension means "applies to all values of it."** Only a
guardrail that needs to *narrow* itself declares a dimension.

## How skills should consume this

A skill (e.g. `gauntlet-tasks`, `gauntlet-implement`) should look up guardrails
by matching its own phase — and platform/language, when it knows them —
against each guardrail's `applies_to`, never by hardcoding "check guardrail
`GR-mvp-sized-tasks`" in its instructions. Tag-based lookup means a guardrail
added later for that phase applies automatically to every skill that runs
in it; a hardcoded reference silently goes stale the moment the guardrail
set changes, since nothing forces every skill that names a guardrail to be
revisited when guardrails are added, removed, or rescoped.

## Current built-in guardrails

Every built-in guardrail's id is prefixed `GR-` so it's recognizable at a
glance anywhere it's referenced (a file listing, a cross-reference in
another guardrail's prose, an agent's own notes).

| id                        | phase(s)             | what it guards                                             |
|---------------------------|-----------------------|--------------------------------------------------------------|
| `GR-adr-required`         | implement              | architecture-sensitive paths get an ADR under `docs/adr/`   |
| `GR-commit-format`        | commit                 | commit messages follow Conventional Commits                 |
| `GR-mvp-sized-tasks`      | tasks                  | tasks are independently demonstrable, MVP-sized slices       |
| `GR-sensor-verified-done` | testing                | "done" is decided by real sensors (tests/lint), not a vibe check |
| `GR-session-handoff`      | implement              | handoff record is updated per chunk, read at session start   |
| `GR-verify-before-done`   | implement, testing     | completion is checked against the Definition of Done         |
| `GR-no-quality-drift`     | implement              | architecture rules and duplication are checked before closing |
| `GR-large-diff-warning`   | implement, commit      | warns on unusually large single changes                      |
| `GR-ownership-boundary`   | (all — no `applies_to`) | changes belonging to another module/project are handed off, not edited in place |

All are `default_strictness: soft` today — advisory, not blocking. An
agent following `core/memory/constitution.md` is the enforcement mechanism
until an automated verdict engine exists.

## Adding a new guardrail

1. Pick an id prefixed `GR-` (e.g. `GR-my-new-rule`) — every built-in
   guardrail's id starts with `GR-` so it reads as a guardrail at a
   glance wherever it's referenced, distinct from a skill, command, or
   plain doc.
2. Write `rules/GR-<name>.yaml` following the schema above, with
   `id: GR-<name>` — not `rules/builtin/`, which is reserved for
   Sanctum's own defaults and gets re-synced on every install. Scope it
   with `applies_to` if it shouldn't apply to every phase, platform, and
   language — omit `applies_to` entirely if it applies unconditionally
   everywhere (see `GR-ownership-boundary` for an example of that).
3. Write the paired `rules/GR-<name>.md` with the guardrail in prose, its
   rationale, and how it's enforced (see any existing file for the
   expected sections: Status, Guardrail, Rationale, Enforcement).
   `sanctum themis add-guardrail` does steps 2-3 for you in one command.
4. If another guardrail's prose needs to reference this one, reference it
   by its full `GR-<name>` id, not a shortened or unprefixed form.
5. If the guardrail needs a new `applies_to` dimension beyond `phase` /
   `platform` / `language`, amend `core/memory/constitution.md` first —
   the vocabulary is deliberately closed.
