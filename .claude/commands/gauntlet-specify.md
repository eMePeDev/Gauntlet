---
description: Create or update the Sanctum spec for a feature.
---
Before drafting, check this project's guardrails (`themis/`, if it has any entries — see `gauntlet themis add-guardrail`/`add-skill`) for relevant guardrails/decisions, and `atlas status` for any module this feature touches. Then run `gauntlet specify <feature-id> "$ARGUMENTS"`, then open the generated spec.md and replace every [NEEDS CLARIFICATION] marker you can resolve from the description above. Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
