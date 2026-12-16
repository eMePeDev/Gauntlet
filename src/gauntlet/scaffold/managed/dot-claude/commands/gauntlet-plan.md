---
description: Generate the implementation plan for a feature.
---
Before drafting the approach, check the guardrails in `themis/rules/` scoped to the `plan` phase (see `gauntlet-specify`). Run `gauntlet plan <feature-id>`, then fill in the generated plan.md and run `gauntlet planned <feature-id>` once it is ready — this also generates tasks.md automatically, so proceed straight to breaking it into concrete tasks (see `gauntlet-tasks`). Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
