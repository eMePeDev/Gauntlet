# Guardrail: Verify before declaring done

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Never declare a task, feature, or session "done" on impression alone.
Before saying so:

- Re-read the task's Definition of Done (see `GR-mvp-sized-tasks`) and check
  it against what was actually implemented, item by item.
- Run the relevant tests/build/lints and confirm they pass — don't infer
  success from having written the code.
- Confirm every `tasks.md` checkbox claimed as complete matches a real,
  reviewable change, not a partial or stubbed one.

Only check a task's box, or announce a feature as finished, once this
verification has actually happened.

## Rationale

"Premature victory" happens when a session drowns in a large context,
loses track of everything still pending, and calls it done just because
it feels finished. That leaves undone work hidden behind a claimed
success, which is worse than an honest "not done yet" — the next session
trusts the claim and builds on top of gaps it doesn't know exist.

## Enforcement

Soft instruction only — no automated check runs this yet. Flag it when a
task or feature is declared complete without evidence (a test run, a
checklist walkthrough, a demo step) that it was actually verified against
its Definition of Done.
