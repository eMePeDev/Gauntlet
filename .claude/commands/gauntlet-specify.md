---
description: Create or update the spec for a feature.
---
Before drafting, read the guardrails in `themis/rules/` whose `applies_to.phase` includes `specify` (or that declare no `applies_to`), plus `core/memory/constitution.md`, for anything relevant to this feature. Then run `gauntlet specify <feature-id> "$ARGUMENTS"`, then open the generated spec.md and replace every [NEEDS CLARIFICATION] marker you can resolve from the description above. Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
