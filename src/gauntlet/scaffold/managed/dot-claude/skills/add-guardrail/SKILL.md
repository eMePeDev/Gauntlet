---
name: add-guardrail
description: 'Create a new guardrail for this project in Gauntlet''s schema — the paired themis/rules/GR-<id>.yaml and GR-<id>.md, applies_to checked against the constitution''s closed vocabulary, and a plain answer on whether `gauntlet verdict` will enforce it or it is guidance only. Use when the user says "add a guardrail", "create a rule", "we should always/never …, make it a rule", "criar um guardrail", "adicionar uma regra", "transforma isso em guardrail".'
user-invocable: true
---

# add-guardrail — a new rule in the project's schema

Goal: a guardrail that loads cleanly, is scoped correctly, and whose
enforcement is stated honestly. The schema is `themis/README.md` ("Schema"
and "Adding a new guardrail"); the loader is `src/gauntlet/rules.py` and
the evaluators are at the bottom of `src/gauntlet/gates.py` (also in
`docs/ENGINE.md`). If this skill and those disagree, they win.

## When to use

The user (or a lesson from the work) asks that something always or never
happen in this project, and it should hold for every future session — not
only this one.

## Steps

1. **Gather the fields** — ask for what the user did not say:
   - `id`: `GR-` followed by lowercase words joined by `-`. Refuse an id
     without the `GR-` prefix. List `themis/rules/*.yaml` and
     `themis/rules/builtin/*.yaml`: refuse an id that already exists in
     `themis/rules/`; if it exists in `builtin/`, warn that a project file
     with that id **replaces** the built-in rule, and go ahead only if
     that is what the user wants.
   - `description`: one sentence, quoted.
   - `default_strictness`: `hard` (blocks commits when it fails) or `soft`
     (prints `WARN`). Default `soft` unless the user asks for a block.
   - `applies_to`: read the "Guardrail scoping" section of
     `core/memory/constitution.md` **now** and accept only the dimensions
     and phase values it lists; omit `applies_to` when the rule applies
     everywhere. A new dimension means amending the constitution first —
     tell the user and stop. Note: `applies_to` tells agents which rules
     to read for their work; `gauntlet verdict` runs every rule-pack rule
     at every stage regardless.
2. **Choose the enforcement.** Only eight `kind`s are checked by code:

   | `kind` | `params` | Fails when |
   |---|---|---|
   | `commit_message_pattern` | `pattern` (Python regex) | the latest existing commit's subject does not match |
   | `path_requires_companion` | `trigger_globs` (list), `companion_glob` | a changed path matches a trigger glob and none matches the companion glob |
   | `diff_size_limit` | `max_changed_lines` | added + removed lines exceed the limit |
   | `import_boundaries` | `layers` ({layer: [globs]}), `forbidden` ({layer: [layers]}), optional `python_roots`, `jvm_roots`, `aliases` | an added line in a layer's file imports a layer it is forbidden to (see `docs/ENGINE.md` for how imports are resolved) |
   | `toth_freshness` | none | a changed path matches a `toth/` flow document's `covers` and the document is not changed too |
   | `toth_references` | none | a `toth/` flow document's `path::symbol`, `covers` glob or `tests` path no longer matches the code, or its front matter is unreadable |
   | `toth_index` | none | `toth/README.md`'s index block differs from what `gauntlet toth index` writes |
   | `handoff_log_required` | none read by the check | a `- [x]` line was added to `specs/<feature-id>/tasks.md` and that feature's `progress.md` did not change |

   Globs use `fnmatch`, where `*` also matches `/`. Changed paths are the
   staged files at pre-commit and the pushed range at pre-push.
   Any other `kind` — pick a short descriptive snake_case name such as
   `naming_convention_required` — is **guidance only**: the verdict prints
   `[GUIDE]` "no automated checker" for it and agents follow it by reading
   it. Tell the user which of the two this rule is before writing it.
3. **Write `themis/rules/<id>.yaml`** (never `themis/rules/builtin/`,
   which `gauntlet init` overwrites):

   ```yaml
   id: <id>
   description: "<one sentence>"
   kind: <kind>
   default_strictness: soft
   applies_to:
     phase: [implement]
   params:
     <kind's params, or {} for guidance only>
   ```

4. **Write the paired `themis/rules/<id>.md`** with these sections:
   `# Guardrail: <title>`, `**Status:**` (where it applies),
   `## Guardrail` (the rule in prose), `## Rationale` (why — the incident
   or need behind it), `## Enforcement` (what checks it: the evaluated
   kind and its strictness, or "Soft instruction only — no automated
   check runs this", truthfully). Reference other guardrails only by
   their full id.
5. **Confirm it loads:** `gauntlet verdict --stage precommit` must list
   the new id (a YAML error stops the verdict). For an evaluated kind,
   show it working: a change that should trip it does, and the fixed
   change passes.
6. **Commit** the two files together, as their own commit.

## Never

- Write into `themis/rules/builtin/` or edit a built-in rule in place.
- Claim a guidance-only rule is enforced, or call a rule `hard` with a
  kind the verdict does not evaluate (it can never block).
- Invent an `applies_to` dimension or phase value the constitution does
  not list.

## Done when

Both files exist with the same id, the verdict lists the rule, and the
user knows whether it blocks, warns, or is guidance only.
