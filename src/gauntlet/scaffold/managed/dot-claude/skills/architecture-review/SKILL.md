---
name: architecture-review
description: 'Check work against the project''s declared architecture in docs/architecture.md — fill the plan''s "Architecture fit" section in the plan phase, and at the end of every task check the changed files'' imports against the layer table, that new code sits where the plan said, and that no logic was duplicated. Reports findings and stops for the user on any exception; never invents rules. Use when writing a plan, before closing a task, and when the user says "review the architecture", "does this respect clean architecture?", "revisa a arquitetura", "isso respeita as camadas?", "tem código duplicado?".'
user-invocable: true
---

# architecture-review — code that follows `docs/architecture.md`

Goal: every plan says where its code goes, and every task leaves the
architecture as declared — no forbidden dependency, no code in the wrong
place, no logic written twice. `docs/architecture.md` is the project's
contract; the dependency rule may also be enforced by an
`import_boundaries` rule (see `docs/ENGINE.md`, `gauntlet verdict`). This
skill covers what a pattern check cannot: placement, intent and
duplication.

## When to use

- **Plan phase:** writing or revising `specs/<feature-id>/plan.md`.
- **End of a task:** after the task's tests pass and before its commit
  (the `task-loop` skill's test-and-demonstrate step).
- Whenever the user asks whether code respects the architecture.

## Steps

1. **Read the contract.** Open `docs/architecture.md`. If it is missing,
   or its Layers table is still empty and Style is unfilled (the
   template `gauntlet init` writes), say so, suggest the user fill it
   (offer a draft from the code's current folders), and stop: do not
   invent layers or rules. A project that states it has no layers is
   reviewed for duplication only (step 5).
2. **Read the guardrails for this work**: every `themis/rules/**/*.yaml`
   whose `applies_to.phase` includes the current phase (`plan`, or
   `implement`), plus every one that declares no `applies_to`, and each
   one's paired `.md`. Note any rule of kind `import_boundaries`: its
   `layers`/`forbidden` should match the Layers table; if they disagree,
   report it — the document wins, and fixing the rule is the user's call.
3. **Plan phase — fill "Architecture fit".** For each new or changed
   module in the plan: its layer (by the table's paths), the
   dependencies it adds and that each is allowed ("May depend on"), and
   any exception. A needed exception is not written as settled: list it
   and stop for the user (step 6). Fill "Flows affected" alongside it,
   from the `toth` skill's Consult part: the flow documents the change
   reads, maps or changes.
4. **End of a task — dependencies and placement.** List the task's
   changed files (`git diff --name-only` for staged or unstaged work).
   For each file in a layer, read its imports (all of them, not only the
   added ones — the verdict sees added lines only) and check each target
   against "May depend on". Check that new files sit where the plan's
   "Architecture fit" and the "Where things go" section say.
5. **End of a task — duplication.** For each new function, class or
   non-trivial block, search the codebase (`grep -rn` for its key names,
   literals and the shape of its logic) for something that already does
   the same. Reuse or extend what exists; a near-copy is a defect even
   when tests pass.
6. **Report.** One line per finding: `file:line — what — which rule or
   section`. Fix what is plainly inside the task's scope. Anything that
   would change the architecture, add an exception, or touch code
   outside the task: stop and ask the user. An approved exception is
   recorded in `docs/architecture.md`'s Exceptions section (what, where,
   why, who approved, date) before the code relying on it is committed.

## Never

- Invent layers, rules or exceptions that `docs/architecture.md` does
  not state, or treat an empty template as permission for anything.
- Change `docs/architecture.md`, the constitution or an
  `import_boundaries` rule without the user's approval.
- Reword an import (aliases, dynamic imports, moving it into a string)
  to get past the verdict: fix the dependency.
- Count a passing test suite or a passing verdict as an architecture
  review: neither sees placement or duplication.

## Done when

The plan's "Architecture fit" names a layer for every module it touches;
or, at the end of a task, every changed file's imports respect the layer
table, new code sits where the plan said, no duplicated logic was found
(or it was removed), and every exception was approved by the user and
recorded.
