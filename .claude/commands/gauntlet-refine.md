---
description: Check a Sanctum spec for unresolved clarifications.
---
Before resolving markers, check this project's guardrails and `atlas status` for anything that settles them (see `gauntlet-specify`). Run `gauntlet refine <feature-id>`. If it reports remaining markers, resolve them in spec.md and re-run until it passes, then run `gauntlet refined <feature-id>`. Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
