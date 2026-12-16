# Guardrail: Respect module/project ownership boundaries

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Before making a change, check whether it falls within the current
project's own responsibility or belongs to another module or project's
ownership. If it belongs elsewhere — even when technically capable of
making the change directly, with full write access and no blocker in the
way — do not edit it in place. Instead:

1. Identify which module/project actually owns that responsibility.
2. Produce a handoff artifact for it: a document describing what's wrong,
   why it matters, and what needs to change.
3. Stop there. Leave the actual fix to whoever (or whichever session)
   works inside that module/project's own scope.

## Rationale

A harness that manages several related projects only works if each
project's boundaries stay legible — otherwise responsibilities blur, the
same class of fix ends up patched inconsistently in whichever project an
agent happened to be sitting in when it noticed the problem, and it
becomes unclear which project is the source of truth for any given piece
of behavior. This mirrors "Scope discipline" (never change code outside
the current task's scope without authorization), but one level up: the
boundary here is the project/module itself, not just the task within it.

This guardrail was established after an agent, working inside Gauntlet
(an install/bootstrap tool whose CLI is deliberately still a placeholder),
found that `scripts/install.sh` seeded an incomplete harness and started
fixing the script directly. The actual content that script seeds is meant
to mirror Sanctum (the separate project that owns the real
specify/refine/plan/tasks/implement engine) — so the fix belonged there,
not in Gauntlet. The correct move was to write up the gap as a handoff
document and stop, not to patch it from the wrong side of the boundary.

## Enforcement

Soft instruction only — no automated check runs this yet. Flag it when:

- a change is made to a file/module that another known project in the
  same ecosystem owns or sources, instead of producing a handoff for that
  project, or
- an agent reaches across a project boundary "just this once" because it
  had the access to do so, without pausing to check ownership first.
