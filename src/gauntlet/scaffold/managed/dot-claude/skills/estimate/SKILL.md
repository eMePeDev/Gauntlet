---
name: estimate
description: 'Estimate how long a feature will take from the finished features most like it, and close the loop when it is done — choose its tags (area, kind, language, integration) and size in specs/<feature-id>/estimate.md, run `gauntlet estimate`, report the range and what it rests on, and after `gauntlet done` write the key points that explain the difference. Use after writing a spec, after writing a task list, after `gauntlet done`, and when the user says "how long will this take?", "estimate this feature", "are our estimates getting better?", "quanto tempo vai levar?", "estima essa feature", "nossas estimativas estão melhorando?".'
user-invocable: true
---

# estimate — learn from what past features took

Goal: every feature carries a lead-time range that rests on this
project's own history, and leaves behind what the next similar feature
needs to be estimated better. The engine does the measuring and the
arithmetic; this skill covers the judgment: tags, size and key points.
The file format and every `gauntlet estimate` form are in
`docs/ENGINE.md`; if this skill and ENGINE.md disagree, ENGINE.md wins.

Lead time is calendar time from the first `specify` to `done`, nights
and waiting for approvals included. It is not the agent's working time.

## When to use

- **After writing a spec** — the first estimate.
- **After writing a task list** — the refined one.
- **After `gauntlet done`** — the key points.
- When the user asks how long something will take, or whether the
  estimates are improving (`gauntlet estimate --report`).

## Steps

### Estimate (after the spec, and again after the task list)

1. **Read the guardrails for this phase**: every
   `themis/rules/**/*.yaml` whose `applies_to.phase` includes it, plus
   every one with no `applies_to`, and each one's paired `.md`.
2. **See the words in use:** `gauntlet estimate --tags`. Similar features
   are found only when they share tags, so reuse a tag whenever one fits.
3. **Write `tags` and `size`** in the front matter of
   `specs/<feature-id>/estimate.md`, each top-level key on its own line:

   ```markdown
   ---
   tags:
     area: [cli, issues]        # parts of the project it changes (required)
     kind: [new-command]        # what sort of work it is (required)
     language: [python]         # what it is written in
     integration: [gh]          # outside systems it talks to
   size: M                      # S, M, L or XL
   ---

   ## Key points
   ```

   Tags are lowercase words joined by `-`. Choose the size from the
   scope in the spec (or the task list), against the finished features you
   can see, not from how hard it feels. When you add a tag nobody has used,
   tell the user which and why. After the task list, change tags or size
   only if the plan changed what the feature is.
4. **Run `gauntlet estimate <feature-id>`** and report to the user: the
   range, what it rests on (the similar features with what they took, or
   the size's default when history is short) and the calibration. If the
   basis looks wrong — a feature listed only because it shares the
   language — say so; do not bend the tags to get another number.

### Key points (after `gauntlet done`)

5. `done` wrote the `actual` block. Read it beside the estimates, the
   feature's `progress.md` and its commits.
6. **Write 3–5 bullets under `## Key points`**: what weighed most, what
   surprised, why the estimate missed (or held), and where the `areas` and
   `languages` the engine measured differ from the tags you predicted. Each
   one should help someone estimate a similar feature: "waiting for
   approval was 4 of the 6 hours", not "went well".
7. Leave the file for the commit that records `done`, together with
   `core/state.json`.

## Never

- Edit the `estimates` or `actual` blocks by hand: the engine owns them,
  and a corrected number teaches the next estimate something false.
- Change a finished feature's tags to match its outcome after the fact,
  or re-estimate it. Adding tags to a feature that never had any is fine.
- Present the range as a promise, or give it without its basis.
- Invent key points: what `progress.md`, the commits and the measured
  times do not show is not one.

## Done when

At specify and tasks: `estimate.md` has tags, size and the phase's
block, and the user has seen the range with its basis. After `done`: 3–5
key points explain the actual against the estimate.
