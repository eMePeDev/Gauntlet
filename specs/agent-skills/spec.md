# Feature Specification: agent-skills

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

Ship four Claude Code skills with the scaffold, so every project that runs
`gauntlet init` (this one included) gets the routines an agent otherwise
improvises — and gets wrong — while working under Gauntlet:

- `task-loop` — implement one task of a feature end to end;
- `verdict-triage` — unblock a commit or push the verdict refused;
- `add-guardrail` — author a new guardrail in the project's schema;
- `public-push-check` — check what is about to become public before a
  push or an issue sync.

### Why

Each skill comes from a concrete failure or a repeated manual routine on
2026-12-16, while implementing `init` and `issue-sync`:

- the handoff record (`progress.md`) was skipped on `init` task A, because
  nothing makes an agent re-read the implement-phase guardrails before
  each task;
- the cost row, the checkbox, the DoD demonstration and the one-commit-
  per-task rule were all applied from memory, task after task;
- verdict blocks (a fixture that looked like an AWS key, the literal
  clarification-marker text written into a `specs/` note, a source change
  with no test) were each diagnosed from scratch;
- adding a guardrail has no tooling: the schema, the paired files and the
  closed `applies_to` vocabulary live only in `themis/README.md` and the
  constitution (`docs/backlog/add-guardrail-command.md`);
- before each push to the public repository, and before enabling issue
  sync, the diff was scanned by hand for local paths, e-mail addresses
  and author identity.

## User Scenarios

- **Implementing the next task.** An agent in a feature's implement phase
  invokes `task-loop` (or `/gauntlet-implement` sends it there). The skill
  walks it through, in order: read the feature's `progress.md` and every
  guardrail scoped to `implement`; note the start time; implement only
  that task; run the test suite and demonstrate the task's own DoD with
  the real CLI; update `progress.md` (done / broken or pending / current
  state / next); append the implement row to `cost.md`; check the box;
  make exactly one commit through the hooks; run `gauntlet sync` if the
  feature is linked to an issue. It stops and asks the user on any
  decision outside the task.
- **A commit is blocked.** The pre-commit hook prints `[BLOCK]` lines. The
  agent invokes `verdict-triage`, which maps each gate to its usual causes
  and the right fix, re-runs `gauntlet verdict --stage precommit` to
  confirm, and never bypasses the hook. When the right fix is to relax a
  gate, it proposes the `themis.toml` override (with a dated comment and
  the condition for removing it) and waits for the user.
- **A team wants a new guardrail.** `add-guardrail` asks for (or derives)
  the id, description, strictness, `applies_to` and enforcement, writes
  `themis/rules/GR-<id>.yaml` and the paired `GR-<id>.md` (Status,
  Guardrail, Rationale, Enforcement), validates `applies_to` against the
  constitution's closed vocabulary, and says plainly whether the verdict
  will evaluate it (only the kinds the engine implements) or whether it is
  guidance an agent follows by reading it.
- **About to push to a public repository.** `public-push-check` finds the
  repository's visibility, lists what would be published (commits not on
  the remote; for features linked to issues with sync on, the spec, plan
  and task list), scans the added lines for local home paths, e-mail
  addresses, private IPs and hostnames, and token-like strings, and
  compares commit author identities with those already public. It reports
  findings and stops for the user's decision when any are found; it never
  pushes by itself.

## Functional Requirements

1. **Where they live.** Each skill is
   `src/gauntlet/scaffold/managed/dot-claude/skills/<name>/SKILL.md`, a
   managed file: `gauntlet init` installs and refreshes it in every
   project, and this repository receives it through its own `init`
   (guarded by `tests/test_scaffold_drift.py`).
2. **Format.** Front matter with `name` (equal to the folder), a
   `description` that says when to use it, including the phrases a user
   would actually say (English and Portuguese, like `harness-bootstrap`),
   and `user-invocable: true`. Body in English, self-contained: it names
   the files and commands it relies on and works in any project set up by
   `gauntlet init`, not only in this repository.
3. **Guardrails by tag, never by id** (constitution, "Guardrail
   scoping"). No skill names an individual `GR-*` guardrail; a skill that
   needs guardrails selects them by `applies_to` (e.g. every guardrail
   whose `phase` includes `implement`, or that declares no `applies_to`).
   A test enforces this over every scaffold skill.
4. **`task-loop`** covers the scenario above, and: never starts a task
   whose predecessor in `tasks.md` is unchecked without saying so; one
   commit per task, never `--no-verify`; never writes the literal
   clarification-marker text anywhere under `specs/` (the
   `clarifications-resolved` gate matches it literally); records start and
   end times in UTC for `cost.md` per the `spec-cost-tracking` skill;
   leaves `gauntlet done` and every approval to the user.
5. **`verdict-triage`** covers every built-in gate (`phase-order`,
   `clarifications-resolved`, `task-diff-sync`,
   `constitution-compliance`, `secret-scan`) and rule-pack results: what
   triggers it, how to find the offending file or line, and the fix that
   keeps the gate meaningful (e.g. split a fake key in a test fixture,
   add the missing test, check off the task the change implements). A
   gate is relaxed only by the user's decision, as a dated `themis.toml`
   override with its removal condition.
6. **`add-guardrail`** writes both files in the schema of
   `themis/README.md`, refuses an id without the `GR-` prefix or one that
   already exists, puts project guardrails in `themis/rules/` (never
   `rules/builtin/`, which `init` refreshes), rejects an `applies_to`
   dimension the constitution does not list, and states which `kind`s the
   verdict evaluates (`commit_message_pattern`, `path_requires_companion`,
   `diff_size_limit`) and that any other kind is guidance only.
7. **`public-push-check`** uses only read commands (`git`, `gh repo view`,
   `gh issue view`); reports each finding with file and line; treats an
   identity already present in the remote's history as not new; and ends
   with a clear "nothing found" or a list for the user to decide on. It
   does not push, edit history or rewrite commits.
8. **Wiring.** The `gauntlet-implement` wrapper points to `task-loop`; the
   setup docs (`AGENTS.md`, `themis/README.md`'s "Adding a new
   guardrail") point to `add-guardrail`; `verdict-triage` and
   `public-push-check` are found by their descriptions.
9. **Tests.** For every scaffold skill: front matter parses, `name`
   matches the folder, `description` is present, no `GR-<id>` appears in
   the body; the drift test covers the copies in this repository; a wheel
   built with `uv build` contains every new file.

## Out of Scope

- New CLI commands (e.g. `gauntlet add-guardrail`): the backlog item stays
  open; the skill covers the need without engine changes.
- Enforcing that agents use the skills (hooks, gates): skills are
  guidance; the verdict stays the enforcement layer.
- Measuring tokens or cost automatically.
- Skills for other assistants than Claude Code.
- Changing the existing `spec-cost-tracking` and `harness-bootstrap`
  skills beyond the references FR8 needs.

## Open Questions

- None. Decided 2026-12-16: these four skills; shipped in the scaffold
  (managed), so adopters get them too.
