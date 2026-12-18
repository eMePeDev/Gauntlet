---
name: toth
description: 'Consult the project''s mapped flows in toth/ before deciding anything about existing code — before writing a spec, a plan or a task list, and before editing code — and map a flow first when it has no document, so decisions come from what the code does, never from assumptions. Covers finding the flows involved (gauntlet toth find), reading them, turning their unknowns into questions for the user, and mapping a flow from the code into toth/<module>/<flow>.md with a Mermaid diagram. Use when a request touches existing code, when a plan lists a flow as "not mapped yet", and when the user says "map this flow", "how does X work?", "what does this change affect?", "mapeia esse fluxo", "como funciona esse fluxo?", "o que essa mudança afeta?".'
user-invocable: true
---

# toth — decide from the mapped flows, never from assumptions

Goal: every spec, plan, task list and code change to existing behaviour
starts from a map of the flows it touches, and anything the map cannot
confirm reaches the user as a question. `toth/` is the source of truth
for how the code behaves (`docs/architecture.md` is the one for how it is
structured). The format, `gauntlet toth find|index` and the checks are in
`docs/ENGINE.md` ("Toth"); if this skill and ENGINE.md disagree,
ENGINE.md wins.

## When to use

- **Consult** — before drafting a spec, a plan or a task list for work
  that touches existing code, and before editing code during a task.
- **Map** — when Consult finds a flow involved that has no document,
  when a plan lists a flow as "not mapped yet", or when the user asks.

A change that only adds new code, touching no existing flow, needs no
map: say so ("none" in the plan's "Flows affected").

## Consult

1. **Read the guardrails for this phase**: every
   `themis/rules/**/*.yaml` whose `applies_to.phase` includes the current
   phase, plus every one with no `applies_to`, and each one's paired
   `.md`.
2. **Find the flows involved.** List the files the request concerns (the
   ones it names, the entry points it implies, the modules around them),
   then run `gauntlet toth find <file>...`. Also read `toth/README.md`'s
   index and the README of each module involved: a flow that passes
   through a module is linked from it even when it lives elsewhere.
   `no mapped flow covers …` means the flow is not mapped yet.
3. **Read each flow found**, all of it: steps, state and data, side
   effects, invariants, pitfalls, unknowns. Compare its `verified_at`
   with the code: `git log --oneline <verified_at>..HEAD -- <covered
   files>`. Commits there mean the map may be behind; re-check those
   steps against the code before relying on them, and refresh the
   document if they changed.
4. **Map what is missing** (the Map part below) before going on. Never
   write a spec, plan or task about a flow from a guess at how it works.
5. **Decide from the map**, and carry it into the work:
   - a **spec** states behaviour that matches the map, and lists every
     unknown that bears on the change under Open Questions;
   - a **plan** fills "Flows affected" (each document read, mapped or
     changed; "not mapped yet" gets a mapping task placed before any task
     that changes that flow), puts the side effects and invariants at
     risk under Risks, with any unknown still open;
   - a **task list** orders mapping tasks first and gives each task that
     changes a flow the step "update its document in the same commit";
   - **during a task**, an unknown that blocks the change is a question
     for the user in chat, not a choice made silently.

## Map

1. **Pick the place.** `toth/<module>/<flow>.md`, where `<module>` is the
   module of the flow's entry point and both names are lowercase words
   joined by `-`. If the module has no `README.md`, write one from
   `templates/module.md` beside this skill.
2. **Read the code from the entry point**, following every call the flow
   makes, until it returns or hands off to another flow (which gets a
   link, not a copy). Read the tests that exercise it.
3. **Write the document from `templates/flow.md`**, filling every
   section:
   - **Steps**: numbered, each citing `` `path::symbol` `` with the path
     relative to the project root;
   - **Diagram**: a Mermaid `sequenceDiagram` of who calls whom; add a
     `flowchart` when the flow branches;
   - **State and data**: what it reads and writes, and where;
   - **Side effects**: one row per effect, with its category
     (`filesystem`, `network`, `database`, `process`,
     `external-service`, `state`) and whether it can be undone;
   - **Invariants**: what must stay true for callers and data;
   - **Pitfalls**: known traps and past bugs, each with the commit that
     fixed it (`git log -S <name>` and `git log -- <file>` find them);
   - **Unknowns**: everything the code did not let you confirm. Never
     present a guess as a step.
   Front matter: `covers` the globs of every file whose change can change
   the flow, `tests` the tests that exercise it, `verified_at` the commit
   you read (`git rev-parse HEAD`).
4. **Link it.** Add the flow to its module's README *Flows*, and to the
   README of every other module it passes through. New domain terms go to
   `toth/glossary.md`.
5. **Index and check.** Run `gauntlet toth index`, then
   `gauntlet verdict --stage precommit`: fix every broken reference,
   glob or test path it reports.

## Never

- Invent behaviour the code does not show, or fill a section with what
  the code "probably" does: that belongs under Unknowns.
- Decide a spec, plan or task from a flow that is involved but not
  mapped.
- Widen or remove `covers` globs to quiet a freshness warning, or edit
  the index block by hand.
- Copy a flow into a second module's folder: link to it.

## Done when

Consult: every flow involved was read (or mapped first), and its
unknowns that bear on the work are with the user. Map: the document has
every section filled from the code, its references resolve, it is in
its module's README and the index, and the verdict shows no broken
reference.
