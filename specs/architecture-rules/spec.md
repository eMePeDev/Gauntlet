# Feature Specification: architecture-rules

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

Let a project declare its architecture (for example clean architecture:
layers and the direction dependencies may point) and have the harness hold
every change to it:

- `gauntlet init` ships a user-owned `docs/architecture.md` template where
  the project writes its layers, its dependency rule and where each kind
  of code lives;
- a new rule-pack kind, `import_boundaries`, lets `gauntlet verdict`
  block a commit whose added imports break the declared dependency rule;
- an `architecture-review` skill covers the judgment the verdict cannot
  check: placing new code in the right layer while planning, and
  reviewing a finished task for layer fit and duplicated logic;
- the plan template gains an "Architecture fit" section, and the built-in
  quality-drift guardrail points at all of the above instead of a command
  that does not exist.

### Why

The user wants the harness to always favour established development
patterns such as clean architecture. Today the built-in quality-drift
guardrail already asks each task to be "checked against the project's
architecture rules", but:

- no file states those rules, so the check has nothing concrete to check
  against;
- nothing enforces it: its kind is guidance only, and its prose points to
  `mimir check-greenfield`, which does not exist;
- the dependency rule — the mechanical core of clean, hexagonal or
  layered architectures ("domain imports nothing from infrastructure") —
  is exactly the kind of rule a commit gate can check, and nothing does.

Clean architecture is a choice per project (a small script may not want
layers), so Gauntlet ships the mechanism and a template, never a fixed
architecture.

## User Scenarios

- **Declaring the architecture.** After `gauntlet init`, the team fills in
  `docs/architecture.md`: style (e.g. clean architecture), a layer table
  (name, paths, may depend on), the dependency rule in prose, where things
  go (entities, use cases, adapters, wiring), and accepted exceptions.
- **Enforcing the dependency rule.** The team adds a project guardrail
  (with the `add-guardrail` skill) of kind `import_boundaries` that
  mirrors the layer table. A commit adding `from app.infra.db import
  Session` to a file under `src/app/domain/` is blocked with the file,
  line, the import and the rule it breaks; moving the dependency behind a
  port in the domain makes the commit pass.
- **Planning a change.** While writing `plan.md`, the agent fills the new
  "Architecture fit" section: which layer each new or changed module
  belongs to and which dependencies it adds, checked against
  `docs/architecture.md`; a change that needs an exception says so there,
  for the user to approve with the plan.
- **Closing a task.** Before committing, `task-loop` (via the guardrails
  scoped to `implement`) leads the agent to the `architecture-review`
  skill: imports of changed files against the layer table, new code in
  the layer the plan said, and a search for existing logic the task
  duplicated.

## Functional Requirements

1. **Template.** `src/gauntlet/scaffold/user/docs/architecture.md`, a
   user-owned file (written by `init` only when absent). Sections:
   *Style*, *Layers* (table: layer, paths, may depend on), *Dependency
   rule*, *Where things go*, *Exceptions*. Guidance for filling it is in
   HTML comments; it contains no clarification marker, so a fresh project
   is never blocked by it. It says that a project without layers may
   state so and leave the table empty.
2. **`import_boundaries` kind** in `src/gauntlet/gates.py`, evaluated like
   the other kinds (staged files at pre-commit, the pushed range at
   pre-push and ci). Params:

   ```yaml
   params:
     layers:                       # layer -> path globs (fnmatch)
       domain: ["src/app/domain/*"]
       application: ["src/app/application/*"]
       infrastructure: ["src/app/infra/*"]
     forbidden:                    # layer -> layers it must not import
       domain: [application, infrastructure]
       application: [infrastructure]
     python_roots: ["src"]         # optional; prefixes for dotted modules
     jvm_roots: ["src/main/java", "src/main/kotlin"]  # optional
     aliases: {"@app/": "src/app/"}  # optional; JS/TS bare specifiers
   ```

   It checks only **added lines** of changed files that belong to a layer
   with a `forbidden` entry, so existing code is not blocked until it is
   touched in a way that adds a violation. Imports are recognised by
   language, from the file extension:
   - Python (`.py`): `import a.b`, `from a.b import c`, relative
     `from .x import y` (resolved against the file's package);
   - JavaScript/TypeScript (`.js .jsx .ts .tsx .mjs .cjs`): `import … from
     "<spec>"`, `import "<spec>"`, `export … from "<spec>"`,
     `require("<spec>")`, `import("<spec>")`; relative specifiers resolved
     against the file's folder, bare ones only through `aliases`;
   - Java/Kotlin (`.java .kt .kts`): `import a.b.C` (with or without `;`,
     `static`, `.*`), resolved through `jvm_roots`.
   An import is mapped to a path (dots to `/`, roots prefixed, the usual
   file endings tried) and then to a layer by the globs; an import that
   maps to no layer (standard library, third-party packages) is ignored.
   A failure lists every violation as `file:line: <layer> imports
   <layer> (<import text>)`. Malformed params (unknown layer in
   `forbidden`, no `layers`) fail the rule with a message naming the
   problem rather than passing silently.
3. **Contract.** `docs/ENGINE.md` documents the kind next to the other
   three: params, which lines it reads, resolution per language, the
   message format. The `verdict-triage` and `add-guardrail` skills list
   it (their tests already require every evaluated kind).
4. **Quality-drift guardrail.** The built-in yaml's description and the
   scaffold's paired prose point to `docs/architecture.md`, the
   `import_boundaries` kind and the `architecture-review` skill; the
   reference to `mimir check-greenfield` is removed. Its enforcement
   section says truthfully that the guardrail itself stays guidance and
   that the dependency rule is enforced only where the project adds an
   `import_boundaries` rule. This repository's user-owned copy of the
   prose is updated the same way.
5. **Plan template.** `plan.md` gains `## Architecture fit` between
   *Approach* and *Affected areas*, with the same placeholder style as
   the other sections: which layer each new or changed module belongs to,
   the dependencies it adds, and any exception to `docs/architecture.md`.
   ENGINE.md's template section is updated; existing plans are not
   touched.
6. **`architecture-review` skill**, a managed scaffold skill in the shape
   of the other four (front matter with `name`, EN+PT `description`,
   `user-invocable: true`; *When to use*, *Steps*, *Never*, *Done when*):
   in `plan`, fill "Architecture fit" from `docs/architecture.md`; at the
   end of a task, check the imports of changed files against the layer
   table, that new code sits where the plan said, and search the codebase
   for logic the task duplicated; report findings and stop for the user
   on any exception. If `docs/architecture.md` is still the empty
   template, say so and suggest filling it rather than inventing rules.
   It names no guardrail by id.
7. **Adopter constitution.** The scaffold's user-owned constitution
   template gains a principle: "Code follows `docs/architecture.md`;
   changing the architecture means changing that document first, with
   the user's approval." This repository's constitution is not amended by
   this feature; that stays the user's decision.
8. **Dogfood.** This repository fills its own `docs/architecture.md`
   (`cli` on top; the command modules `phases`, `verdict`, `gates`,
   `issues`, `scaffolding`, `plugins` below it; `state`, `config`,
   `rules`, `templates`, `layout`, `github` at the base — the base never
   imports a command module or `cli`, command modules never import `cli`)
   and adds a project guardrail of kind `import_boundaries` encoding it,
   which the current code passes (checked 2026-12-18: no base module
   imports a command module, none imports `cli`).
9. **Tests.** Temp git repos for each language: a forbidden import added
   in a layered file blocks with the documented message; the same import
   in a non-layered file, an import mapping to no layer, and an
   already-present violation in an untouched line all pass; relative
   Python and JS imports resolve correctly; `aliases`, `python_roots` and
   `jvm_roots` work; malformed params fail with a clear message. Scaffold
   tests: `init` writes `docs/architecture.md` once and never overwrites
   it; the new skill passes the scaffold skill tests; the plan template
   has the new section.

## Out of Scope

- Parsing source with real language parsers (AST): v1 recognises import
  lines with patterns per language, documented as such.
- Detecting cycles, counting coupling, or checking rules other than
  "layer A must not import layer B".
- Checking whole files or the whole repository (only added lines).
- Running external tools (import-linter, ArchUnit, dependency-cruiser);
  a project can still run them as its own sensors.
- Picking an architecture for the project, or shipping an enabled
  `import_boundaries` rule in `rules/builtin/` (layers are per project).
- Go, Rust, C#, Swift and other languages: later, as the need appears.
- Amending this repository's constitution.

## Open Questions

- None. Decided 2026-12-18 (to confirm with the user before `refined`):
  v1 languages are Python, JavaScript/TypeScript and Java/Kotlin; only
  added lines are checked; the architecture document and the dependency
  rule are per project, never imposed; the plan template gains an
  "Architecture fit" section; the skill is included.
