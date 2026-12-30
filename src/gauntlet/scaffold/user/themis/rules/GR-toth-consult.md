# Guardrail: Consult the mapped flows before deciding

**Status:** Applies globally, the same way for every project using this harness, in the `specify`, `plan`, `tasks` and `implement` phases.

## Guardrail

Before writing a spec, a plan or a task list for work that touches
existing code, and before editing that code during a task, find the
flows involved (`gauntlet toth find <file>...`, the `toth/README.md`
index, the module READMEs) and read their documents. A flow that is
involved but has no document is mapped first, from the code. What a map
leaves unconfirmed that bears on the work goes to the user — as a spec's
Open Questions, a plan's Risks, or a question in chat during a task —
never as an assumption written down as fact. The `toth` skill walks
through both consulting and mapping.

## Rationale

A change made without knowing the flow it lands in breaks things far
from its diff: a file another step expects, a field read elsewhere, a
side effect nobody listed. Writing specs and tasks from a guess at how
the code works turns that guess into requirements. The map exists so
the decision is made from what the code does.

## Enforcement

Soft instruction only — no automated check runs this (`gauntlet verdict`
reports it as `GUIDE` with "no automated checker"). The checks that
evaluate the maps themselves are separate rules of kinds
`toth_freshness`, `toth_references` and `toth_index`.
