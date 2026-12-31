# Guardrail: Completion must be backed by a sensor's verdict, not the agent's judgment

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

A task or feature must never be marked done based on the agent reading
the code and deciding it looks correct, nor on a shallow, partial probe
(e.g. one `curl` returning `200`). Completion must be backed by actually
executing the project's defined sensors — test runner, linter, type
checker, and any other check the project defines — and reading their
real exit code / pass-fail verdict.

If the project defines a sensor for something (tests, lint, types,
build), that sensor must run at the end of the task and its result is
what decides pass/fail — not the agent's read of the output.

## Rationale

The agent must not be the judge of its own work. Given a large context
and pressure to move on, it will look at code it just wrote and decide
it's "good enough" without running anything — or run one shallow check
(a single successful request) and generalize that into "it works end to
end." Instructions alone ("test this before finishing") don't force
correct behavior, because judgment is still the agent's. Only an
external tool that returns a binary signal — pass or fail, `0` or `1` —
removes that subjectivity. Spec-driven frameworks that only *describe*
what to test without *forcing* the sensors to run at task end will keep
letting broken work through with a green-looking narrative on top.

## Enforcement

The `project-checks` gate of `gauntlet verdict` runs the sensors declared
under `[checks]` in `themis.toml` and blocks on their exit code, on push
and on `gauntlet done`. This rule covers what the gate cannot see, the end
of each task, and is an instruction there. Flag it when:

- the project has tests, a linter or a type checker that `[checks]` does
  not declare, or
- a task/feature is declared done without the project's test/lint/type
  commands having actually been executed, or
- "verification" consists only of a manual/shallow probe (a single
  request, a visual glance at output) instead of the project's real
  automated checks.
