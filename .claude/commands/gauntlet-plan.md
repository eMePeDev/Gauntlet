---
description: Generate the Sanctum implementation plan for a feature.
---
Before drafting the approach, check this project's guardrails and `atlas status` for the modules this plan touches (see `gauntlet-specify`). Run `gauntlet plan <feature-id>`, then fill in the generated plan.md and run `gauntlet planned <feature-id>` once it is ready — this also generates tasks.md (or per-module task placeholders in hub mode) automatically, so proceed straight to breaking it into concrete tasks (see `gauntlet-tasks`). Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
