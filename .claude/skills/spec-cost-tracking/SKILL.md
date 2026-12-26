---
name: spec-cost-tracking
description: Record how much wall-clock time and how many tokens each phase of a spec's lifecycle (specify, refine, plan, tasks, implement) consumed, appending to specs/<feature-id>/cost.md. Applied automatically as part of every gauntlet-specify/refine/plan/tasks/implement command in this harness — not meant to be invoked directly.
---

# spec-cost-tracking — cost accounting across a spec's lifecycle

Goal: `specs/<feature-id>/cost.md` ends up with one row per phase the
feature has been through, so the team can see how much time and how many
tokens each phase — and the feature overall — actually cost.

This is the **agent's** working time only. How long the feature took from
spec to done, and how long each phase lasted with its waiting, is measured
by the engine (`gauntlet done`, in `specs/<feature-id>/estimate.md`), which
also reads the sum of this file's rows: write real start and finish times.

## When this runs

Each `gauntlet-specify`/`gauntlet-refine`/`gauntlet-plan`/`gauntlet-tasks`/
`gauntlet-implement` command wraps its phase with this accounting. It is not
a standalone thing to invoke on its own.

## Before the phase's real work starts

1. Capture the start time: `date -u +%Y-%m-%dT%H:%M:%SZ`.
2. Note the current token/cost figure so a delta can be computed after —
   the exact source depends on what's available in this environment:
   ask the user to run `/cost` and share the number if nothing else works,
   or use the `ccusage` CLI (https://github.com/ryoppippi/ccusage) if it's
   on `PATH` to read it directly from the local session logs, whichever is
   available. If neither is available, skip the token column for this row
   rather than guessing a number.

## After the phase's real work finishes

1. Capture the end time the same way.
2. Get the token/cost figure again the same way as before, and compute the
   delta.
3. Append one row to `specs/<feature-id>/cost.md` (create the file with a
   header row if it doesn't exist yet):

   ```
   | Phase | Started | Finished | Duration | Tokens |
   |---|---|---|---|---|
   | specify | 2026-01-01T10:00:00Z | 2026-01-01T10:15:00Z | 15m | ~12k |
   ```

   Duration is the human-readable difference between start and end;
   Tokens is the delta from step 2, or `—` if it couldn't be determined.

## Notes

- Never block or fail the phase's actual work over a missing token
  figure — accounting is best-effort, the phase's real command is not.
- If `specs/<feature-id>/cost.md` doesn't exist yet, this is the first
  phase recorded for that feature — create it, don't treat that as an
  error.
