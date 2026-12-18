# Feature Specification: flow-map

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

Before the harness changes existing code, it must know how that code
behaves: the flow it belongs to, the state it reads and writes, its side
effects and what must not break. This feature gives every project a
knowledge base for that, **Toth** (after the Egyptian god of writing and
knowledge, beside Themis, the rules), and makes the lifecycle use it:

- a `toth/` folder, organised by module, holding one Markdown document
  per mapped process or flow, with Mermaid diagrams — the source of truth
  for how the code behaves, the way `docs/architecture.md` is for how it
  is structured;
- a `toth` skill that makes the harness consult the maps before it
  decides anything — while writing a spec, a plan or a task list, and
  before editing code — and map a flow first when it has no document, so
  specs and tasks are written from what the code does, not from
  assumptions;
- `gauntlet toth find` answers "which mapped flows cover these files?";
- the plan template gains a "Flows affected" section, so every plan says
  which flows it reads, maps or changes, and mapping a flow that has no
  document yet comes before changing it;
- three verdict checks that keep the maps honest: a map whose covered
  code changed without it, references to files or symbols that no longer
  exist, and an index that is out of date;
- `gauntlet plan` and `gauntlet implement` refuse to start while the
  current branch is behind its remote, so work never starts from a stale
  repository.

### Why

Gauntlet will change existing code, in this repository and in adopting
projects. A change made without knowing the flow it lands in breaks
things far from the diff: a file another step expects, an issue body
another command parses, a state field read elsewhere. Today that
knowledge lives only in whoever wrote the code, or in an agent session
that ends and forgets it. Lessons from bugs are lost the same way.
`docs/architecture.md` says where code goes, but nothing says what the
code does. And nothing checks that work starts from the latest version of
the repository, so a plan can be written against code that has already
changed upstream.

## User Scenarios

- **Writing a spec for a change to existing code.** Before drafting, the
  agent follows the `toth` skill: it runs `gauntlet toth find` on the
  files the request concerns and reads the flow documents found. A flow
  the change touches that has no document is mapped first. Every
  document's *Unknowns* that bear on the change become the spec's Open
  Questions, for the user to answer, instead of guesses in its
  requirements.
- **Planning a change to existing code.** While writing `plan.md`, the
  agent fills "Flows affected": for each flow the feature touches, its
  document under `toth/`, or "not mapped yet". A flow that is not mapped
  yet gets a mapping task placed before any task that changes it.
- **Mapping a flow.** Following the `toth` skill, the agent reads the
  code from the entry point, writes
  `toth/<module>/<flow>.md` from the template (steps with
  `path::symbol` references, a Mermaid sequence diagram, state and data,
  a side-effects table, invariants, pitfalls, tests, unknowns), records
  the commit it checked the map against, and runs `gauntlet toth index`.
  What it could not confirm from the code goes under "Unknowns", never
  stated as fact.
- **Implementing a task.** Before editing code, `task-loop` has the agent
  read the flow documents the plan lists. When the task changes the
  flow's behaviour, the same commit updates its document.
- **A stale map.** A commit changes `src/gauntlet/issues.py`, which the
  `issue-sync` flow document covers, without touching that document: the
  verdict prints a `WARN` naming the document and the changed file.
  Committing the updated document clears it.
- **A broken reference.** A function the map cites is renamed: the
  verdict reports the document, the reference and that the symbol is no
  longer found in the file.
- **Starting from a stale repository.** The current branch is two
  commits behind `origin/main`: `gauntlet implement flow-map` exits 1
  saying so and to pull first. Offline, or on a branch with no upstream,
  it prints a warning and continues.

## Functional Requirements

1. **Layout.** A project's knowledge base is the `toth/` folder at its
   root:

   ```
   toth/
     README.md          index: modules and their flows
     glossary.md        domain terms
     <module>/
       README.md        the module's overview
       <flow>.md        one mapped process or flow
   ```

   `<module>` and `<flow>` are lowercase words joined by `-`. A flow that
   spans several modules lives under the module of its entry point;
   other modules' READMEs link to it rather than repeating it.
2. **Scaffold.** `gauntlet init` writes `toth/README.md` (with an empty
   index block) and `toth/glossary.md` when they are absent, as
   user-owned files it never overwrites. A project with no `toth/` at all
   is valid: every check below passes when there is nothing to check.
3. **Flow document.** Starts with YAML front matter, then fixed sections:

   ```markdown
   ---
   module: <module>
   flow: <flow>
   covers: [<glob>, ...]      # files whose change may change this flow
   verified_at: <commit sha>  # the commit this map was checked against
   tests: [<path>, ...]       # tests that exercise this flow
   ---
   # Flow: <title>
   ## Purpose
   ## Entry point
   ## Steps            numbered; each cites `path::symbol`
   ## Diagram          a Mermaid sequenceDiagram; a flowchart too when it branches
   ## State and data   what it reads and writes, and where
   ## Side effects     table: category | effect | reversible
   ## Invariants       what must stay true
   ## Pitfalls         known traps and past bugs, each with its fix commit
   ## Unknowns         what the mapping could not confirm
   ```

   Side-effect categories: `filesystem`, `network`, `database`,
   `process`, `external-service`, `state`. Globs use `fnmatch`, as the
   other rule kinds do.
4. **Module README.** Sections: *Responsibility*, *Entry points*,
   *Depends on* (other modules), *Layer* (its layer in
   `docs/architecture.md`, when the project declares layers), *Flows*
   (links to this module's flow documents and to flows elsewhere that
   pass through it).
5. **Templates.** The flow and module templates ship with the `toth`
   skill (managed files), so `gauntlet init` keeps them current.
6. **`gauntlet toth index`.** Rewrites the block between whole-line
   `<!-- toth:index:start -->` and `<!-- toth:index:end -->` markers in
   `toth/README.md`: one entry per module, listing its flows (title from
   each document's `# Flow:` heading, linked). Text outside the markers is
   left as is. Exits 1 if `toth/README.md` or its markers are missing.
7. **Rule kinds.** Three new kinds in `src/gauntlet/gates.py`, each
   shipped as a built-in rule (`themis/rules/builtin/`, with its paired
   guardrail document), default strictness `soft`, overridable per id in
   `[gates]` like any rule:
   - `toth_freshness` — fails when a changed path matches a flow
     document's `covers` and that document is not among the changed
     paths; the message names each document and the changed files. The
     changed paths are the same set the other kinds use (staged files at
     pre-commit, the pushed range at pre-push and ci).
   - `toth_references` — fails when a flow document cites `path::symbol`
     (in backticks) and the path does not exist, or the symbol does not
     occur as a whole word in that file; also when a `covers` glob or a
     `tests` path matches nothing. Checks every flow document, not only
     changed ones. The symbol check is textual, so it works for every
     language.
   - `toth_index` — fails when the index block differs from what
     `gauntlet toth index` would write; the message says to run it.
   A flow document with unreadable front matter fails `toth_references`
   with the file and the parse error, and is skipped by the other two.
8. **Plan template.** `gauntlet plan` adds a section after "Architecture
   fit":

   ```markdown
   ## Flows affected

   [<the clarification marker>: the toth/ flow documents this change reads, maps or changes; "not mapped yet" for a flow with no document, which gets a mapping task before any task that changes it; "none" when no existing flow is touched]
   ```

   `docs/ENGINE.md` documents the new template.
9. **Repository up to date.** Before `gauntlet plan`, `gauntlet refined`
   (which generates the plan) and `gauntlet implement` do their work,
   they check the git repository at the project root:
   - not a git repository, no upstream for the current branch, or
     `git fetch` fails (offline, no access): print a warning saying the
     check was skipped and why, and continue;
   - the branch is behind its upstream after fetching: exit 1, naming the
     upstream and how many commits behind, and saying to update the
     branch first; nothing is written or recorded;
   - ahead only, or equal: continue silently.
   Uncommitted changes never block: the lifecycle itself leaves `spec.md`
   and `plan.md` uncommitted between phases. `--skip-sync-check` skips the
   whole check, for a deliberate offline session, and says so.
10. **`toth` skill** (managed, `.claude/skills/toth/SKILL.md`), in two
    parts:
    - **Consult** — used before writing a spec, a plan or a task list, and
      before editing code: find the flows involved (`gauntlet toth find`
      on the files concerned, the index, the module READMEs), read them,
      and decide from them. A flow that is involved but not mapped is
      mapped first (below). A document whose `verified_at` is far behind
      the code it covers is re-checked before it is trusted. Unknowns
      that bear on the decision go to the user — as Open Questions in a
      spec, as Risks in a plan, or as a question in chat during a task —
      never as assumptions.
    - **Map** — start at the entry point, follow the calls, record state
      and side effects, write invariants and pitfalls, put anything
      unconfirmed under Unknowns; fill the templates; finish with
      `gauntlet toth index` and `gauntlet verdict`. It never invents
      behaviour the code does not show.
11. **`gauntlet toth find <path>...`.** Prints each flow document whose
    `covers` matches any given path (path, title, and the matching
    paths), one per line; with `--json`, a list of objects with the same
    fields. Prints "no mapped flow covers <paths>" and exits 0 when
    nothing matches, so the agent knows to map; exits 1 only when `toth/`
    is missing.
12. **Lifecycle wiring.**
    - The `gauntlet-specify`, `gauntlet-plan` and `gauntlet-tasks`
      commands' instructions tell the agent to consult Toth through the
      `toth` skill before drafting.
    - A built-in guidance guardrail, scoped to the `specify`, `plan`,
      `tasks` and `implement` phases, states the rule: consult the maps
      before deciding, map what is missing, never assume a flow's
      behaviour.
    - `task-loop` skill: before editing code, read the flow documents the
      plan lists; when the task changes a flow's behaviour, update its
      document (and `verified_at`) in the same commit.
    - `architecture-review` skill: when filling "Architecture fit", also
      fill "Flows affected".
    - A module README's *Layer* agrees with `docs/architecture.md`; when
      they disagree, the architecture document wins and the README is
      fixed.
13. **Contract and docs.** `docs/ENGINE.md` covers the `toth/` layout,
    the flow front matter, `gauntlet toth index`, `gauntlet toth find`, the three
    kinds, the plan section and the repository check. `themis/README.md` lists the
    new kinds.
14. **Dogfood.** Gauntlet maps at least one of its own flows — the issue
    sync run by phase commands — under `toth/`, and its verdict passes
    with the three rules on.

## Out of Scope

- Mapping a whole repository automatically, or generating flow documents
  from code without an agent reading it.
- Checking Mermaid syntax or rendering diagrams; image files as diagrams.
- Checking that a map's prose is still correct: the checks catch a map
  whose covered code changed and references that broke, not wrong
  descriptions.
- Code that lives in a repository other than the project root: the
  repository check and the rule kinds act on the project root's
  repository only.
- Pulling, rebasing or merging for the user: the repository check only
  reports.
- Publishing `toth/` documents to GitHub issues.

## Open Questions

None. Decided with the user on 2026-12-18:

- The knowledge base is the `toth/` folder, organised by module, then by
  flow, with Mermaid diagrams.
- Flows are mapped on demand, as features touch them, not all at once.
- The harness consults the maps from the spec phase on, and a flow's
  unknowns reach the user as questions rather than assumptions.
- The freshness check starts `soft`; a project can make it `hard` in
  `[gates]`.
- The repository check blocks only when the branch is behind its
  upstream, and degrades to a warning when it cannot check.
