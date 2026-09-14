# Guardrail: Tasks must be MVP-sized vertical slices

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Every task in `tasks.md` must be scoped as a small, independently
demonstrable slice of the feature ("MVP-sized"), never a partial layer of
a bigger build. A task should:

- Be completable and verified within a single focused session, without
  depending on a later task just to prove it works.
- Ship something that actually runs on its own — not "half a model" or
  "half a screen" — so if work stops right after it, the repo is left
  working, not mid-collapse.
- Carry its own Definition of Done (how to demonstrate/verify it), not
  just a description of code to write.

## Rationale

Trying to implement an entire feature in one uninterrupted pass ("One
Shot Hero") blows past the context window mid-task, produces
hallucinated or half-finished code, and leaves the next session to
untangle a minefield of changes that don't cohere with anything.
MVP-sized vertical slices turn every task completion into a safe
checkpoint: a session that gets cut short only costs the current task,
never the whole feature.

## Enforcement

Soft instruction only — no automated check runs this yet. Flag it during
the `tasks` phase when an item in `tasks.md`:

- has no stated way to demonstrate or verify it standalone, or
- bundles multiple layers of the feature into a single checkbox (e.g.
  "build the entire backend" or "implement all screens").

Push back and split such tasks before the feature is approved into
`implement`.
