---
description: Generate the task list for a feature.
---
`gauntlet planned <feature-id>` already generated tasks.md — open it, check the guardrails in `themis/rules/` scoped to the `tasks` phase, break the plan into concrete, checkable tasks — mapping tasks for flows the plan lists as not mapped yet first, per the `toth` skill — and run `gauntlet approve <feature-id>` once it's ready. That also enters the implement phase automatically (see `gauntlet-implement`). Only run `gauntlet tasks <feature-id>` directly if you need to regenerate the skeleton (e.g. after revising plan.md). Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
