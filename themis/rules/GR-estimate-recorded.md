# Guardrail: Estimate every feature, then record what it took

**Status:** Applies globally, the same way for every project using this harness, in the `specify`, `tasks` and `implement` phases.

## Guardrail

A feature gets its tags, size and first estimate when its spec is
written, before the plan is approved (`gauntlet estimate <feature-id>`),
and a refined estimate when its task list is written. After `gauntlet
done`, which records the time it really took, 3–5 key points go in
`specs/<feature-id>/estimate.md`: what weighed, what surprised, why the
estimate missed. The `estimate` skill walks through each moment. The
engine's blocks in that file are never edited by hand.

## Rationale

An estimate is only as good as the history behind it. Each feature
finished without tags or key points is one the next similar feature
cannot learn from, and an estimate written after the work is done
measures nothing.

## Enforcement

Soft instruction only — no automated check runs this (`gauntlet verdict`
reports it as `GUIDE` with "no automated checker"). `gauntlet done` prints
a reminder to write the key points.
