---
requires_tests: true
version: 1
---
# Gauntlet Constitution

## Principles

1. **Specify before you build.** Every feature ships from an approved spec, plan, and task list before implementation begins.
2. **No unresolved unknowns.** `[NEEDS CLARIFICATION]` markers must be resolved before a spec can move to planning.
3. **Tests travel with code.** Source changes are expected to ship with matching test changes.
4. **The verdict is binding.** `themis verdict` failures block commits and CI. Gates are adjusted deliberately in `themis.toml`, never bypassed silently.
5. **Guardrails first.** Always search and use the skills and guardrails present in `themis/` before acting — this avoids repeating known bugs, avoids rework, and keeps the code clean and testable.
6. **Atlas is the source of truth.** Atlas must be used as RAG for decision-making when creating, analyzing, and implementing specs.
7. **Scope discipline.** Never change code outside the current task's scope without explicit authorization, and never change code without a task backing it.

## Amendment process

Amendments are made by editing this file and re-running `themis approve-charter`.
