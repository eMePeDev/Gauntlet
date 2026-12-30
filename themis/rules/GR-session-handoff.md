# Guardrail: Handoff log after every implemented task

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

After each task/chunk is implemented — not only at the end of a session —
update a persistent handoff record for the feature (e.g.
`specs/<feature-id>/progress.md`) with:

- what was just done,
- what broke, was skipped, or is still pending,
- what the current state of the code actually is,
- what the next task/step is expected to be.

Before starting work, a session must read this record first, instead of
reconstructing the state from scratch by re-reading the whole codebase.

## Rationale

Every new session starts with no memory of what came before — like a
shift-work team with no handover. Without a running log, the incoming
session burns a large share of its context just figuring out what
happened, what's done, and what's broken, before it can do anything
useful. Updating the handoff record right after each task (while the
context is still fresh and accurate) instead of waiting for the session
to end makes sure a checkpoint always exists, even if the session gets
cut short mid-task.

## Enforcement

The verdict checks one part of this: a change that checks off a task in
`specs/<feature-id>/tasks.md` must also change that feature's
`progress.md`, or it prints `WARN` (kind `handoff_log_required`, `soft`).
The rest is an instruction, and is intentionally **not** tied to commit
boundaries — a commit may only land
once at the end of a task, but the handoff record should already reflect
each chunk implemented before that. Flag it when:

- a meaningful chunk of implementation work happens with no corresponding
  update to the feature's handoff record, whether or not that chunk was
  committed yet, or
- a session starts implementation work without first reading the
  existing handoff record for that feature.
