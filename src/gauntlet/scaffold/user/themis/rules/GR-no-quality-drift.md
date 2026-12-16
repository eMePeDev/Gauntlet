# Guardrail: No accumulated quality drift

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Before closing a task, its changes must be checked against the project's
architecture rules (constitution, ADRs, established patterns — see
`mimir check-greenfield`) and scanned for logic that already exists
elsewhere in the codebase. Compiling and passing the tests that already
exist is not enough: code can do both while still violating architecture
or duplicating logic that should have been reused.

## Rationale

Quality loss compounds. A session that is otherwise excellent
spec-driven work — clean code, well documented — but bleeds even a small
percentage of quality per feature (say 5%) will, over a system built out
to real scale (the kind of size a million-line codebase reaches), end up
producing something horrible. Each session inherits the last one's drift
and adds its own on top. The harness's core promise is to hold quality
flat across iterations, not just to make any single iteration look good
in isolation.

## Enforcement

Soft instruction only for now — no automated check runs this yet.
Flag it when a task closes and:

- new or changed code isn't checked against the project's stated
  architecture rules, or
- logic was written from scratch where equivalent logic already exists
  elsewhere in the codebase (duplication instead of reuse), or
- the task's own sensors (see `GR-sensor-verified-done`) pass while
  architecture/duplication were never actually checked — a green test
  suite is not proof of architectural conformance.

Once the verdict engine exists, this becomes a required check step
alongside `GR-sensor-verified-done`, not a substitute for it.
