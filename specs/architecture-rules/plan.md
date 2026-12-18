# Implementation Plan: architecture-rules

**Depends on:** `specs/architecture-rules/spec.md` (must be refined and approved)

## Approach

1. **Added lines with their position** (FR2). A new helper in
   `gates.py`, `added_lines(root, mode) -> list[AddedLine(path, line,
   text)]`, built from `git diff -U0 -M` (renames add no lines) for the same range the other rule
   kinds use (`--cached` at pre-commit; `@{u}...HEAD`, else `HEAD~1..HEAD`,
   else the whole tree from the empty tree for prepush/ci). It parses
   `+++ b/<path>` and `@@ … +<start>[,<n>] @@` hunks; deleted files and
   binary diffs contribute nothing. `diff_text`/`changed_files` stay as
   they are.

2. **`src/gauntlet/boundaries.py`** — pure functions, no git, no I/O, so
   every language case is a plain unit test:
   - `extract_imports(path, text) -> list[str]` per language by
     extension, with line-anchored patterns:
     - Python: `^\s*import\s+([\w.]+)`, `^\s*from\s+(\.*[\w.]*)\s+import\b`;
     - JS/TS: `\bfrom\s+["']([^"']+)["']`, `^\s*import\s+["']([^"']+)["']`,
       `\brequire\(\s*["']([^"']+)["']\s*\)`, `\bimport\(\s*["']([^"']+)["']\s*\)`
       — `from` on its own line covers multi-line `import { … } from "x"`
       and `export … from`; `import type` is matched the same way;
     - Java/Kotlin: `^\s*import\s+(?:static\s+)?([\w.]+?)(?:\.\*)?\s*;?\s*$`
       (Kotlin `as` aliases stripped).
   - `resolve(path, spec, params) -> list[str]` — candidate repository
     paths for an import:
     - Python absolute `a.b.c` → `a/b/c.py`, `a/b/c/__init__.py`, and the
       same prefixed by each `python_roots` entry; relative `.x`/`..x`
       resolved against the importing file's folder;
     - JS/TS relative → joined to the file's folder, tried as-is and with
       `.ts .tsx .js .jsx .mjs .cjs` and `/index.*`; bare specifiers only
       when they start with an `aliases` key (key replaced by its value),
       otherwise `[]`;
     - Java/Kotlin `a.b.C` → `a/b/C.java`, `a/b/C.kt` under each
       `jvm_roots` entry, plus the package folder `a/b/` for `.*`
       imports.
   - `layer_of(path, layers) -> str | None` — first layer whose `fnmatch`
     glob matches (a folder candidate matches `glob` or `glob/*`).
   - `check(added, params) -> list[str]` — for each added line in a file
     whose layer has a `forbidden` entry, every import whose resolved
     layer is in that list yields
     `<file>:<line>: <layer> imports <layer> (<stripped line>)`.
   - `validate(params) -> str | None` — `layers` missing or not a mapping
     of lists, a `forbidden` key or value naming an unknown layer, roots
     or aliases of the wrong type.

3. **Evaluator** `_evaluate_import_boundaries` registered in
   `_RULE_EVALUATORS`: invalid params → fail with `Invalid
   import_boundaries params: <problem>`; violations → fail with `<n>
   forbidden import(s): ` + the lines joined by `; `; else pass
   (`no forbidden imports in added lines`). Because the evaluator joins
   the map, `tests/test_scaffold_skills.py` immediately requires
   `verdict-triage` and `add-guardrail` to list the kind: both skills'
   tables gain it in the same task.

4. **Template and constitution** (FR1, FR7).
   `src/gauntlet/scaffold/user/docs/architecture.md` (the generic
   user-owned path mapping already handles a new folder), sections per
   FR1, guidance in `<!-- -->` comments, including how the table maps to
   an `import_boundaries` rule. Adopter constitution template: new
   principle 8 with FR7's wording. `init`'s report shows it as
   `created`/`kept` like the other user-owned files.

5. **Plan template** (FR5). `templates.render_plan` gains `##
   Architecture fit` between *Approach* and *Affected areas*, with the
   same placeholder style; ENGINE.md's plan template block updated
   byte-for-byte; existing `plan.md` files are not regenerated.

6. **`architecture-review` skill** (FR6) in
   `scaffold/managed/dot-claude/skills/architecture-review/SKILL.md`,
   shared shape; added to the scaffold skill tests' user-invocable set
   and `tests/test_init_claude.py`; ENGINE.md's list of shipped skills.
   `task-loop` is not edited: it already reads every guardrail scoped to
   `implement`, and the quality-drift guardrail's prose will point to the
   skill.

7. **Quality-drift guardrail** (FR4). Managed
   `scaffold/managed/themis/rules/builtin/<quality-drift>.yaml`
   description, user-owned scaffold prose
   `scaffold/user/themis/rules/<quality-drift>.md`, and this
   repository's copy of that prose (edited in place, user-owned): point
   to `docs/architecture.md`, `import_boundaries` and the
   `architecture-review` skill; drop `mimir check-greenfield`; the
   enforcement section states the truth (guidance; the dependency rule
   is enforced only by a project `import_boundaries` rule).

8. **Dogfood** (FR8). This repository's `docs/architecture.md` with the
   three layers (`cli`; command modules `phases verdict gates issues
   scaffolding plugins`; base `state config rules templates layout
   github boundaries`), and a project guardrail written with the
   `add-guardrail` skill, kind `import_boundaries`, `default_strictness:
   hard`, `python_roots: ["src"]`, layers mapped to
   `src/gauntlet/<module>.py`, forbidding base → command and cli, command
   → cli.

### Suggested task slices

- **A** — `added_lines`, `boundaries.py` for Python, the evaluator,
  ENGINE.md's kind section, both skills' tables. Tests: unit tests of
  extraction/resolution/validation plus temp-repo verdict tests (block
  with message, non-layered file, no-layer import, untouched old line,
  relative import, `python_roots`, malformed params).
- **B** — JS/TS and Java/Kotlin extraction and resolution (`aliases`,
  `jvm_roots`, multi-line `from`, `.*`), with the same kinds of tests.
- **C** — `docs/architecture.md` template, adopter constitution
  principle, plan template section (+ ENGINE.md). Tests: `init` writes
  the doc once and keeps an edited one; `render_plan` has the section in
  order; a fresh project's verdict is not blocked by the template.
- **D** — `architecture-review` skill and the quality-drift guardrail
  fix (builtin yaml, scaffold prose, this repo's prose).
- **E** — dogfood: this repository's `docs/architecture.md` and its
  `import_boundaries` guardrail; demonstrated by a planted `from
  gauntlet.cli import …` in a base module in a throwaway clone being
  blocked, and the real tree passing.

## Architecture fit

- `boundaries.py` is new and pure (imports nothing from `gauntlet`); it
  sits at the base. `gates.py` (command layer) imports it — the
  direction the dogfood rule allows.
- `templates.py`, `scaffolding.py` and `phases.py` keep their current
  dependencies; no base module gains an import of a command module.
- No new third-party dependency (patterns, `fnmatch`, `posixpath`).

## Affected areas

- New: `src/gauntlet/boundaries.py`; `scaffold/user/docs/architecture.md`;
  `scaffold/managed/dot-claude/skills/architecture-review/SKILL.md` (+ its
  copy in `.claude/skills/`); `tests/test_boundaries.py`,
  `tests/test_import_boundaries_verdict.py`; this repository's
  `docs/architecture.md` and its new `themis/rules/` guardrail pair.
- Changed: `src/gauntlet/gates.py` (`added_lines`, evaluator),
  `templates.py` (plan section), scaffold adopter constitution, scaffold
  quality-drift yaml (managed) and prose (user-owned), this repository's
  quality-drift prose, `verdict-triage` and `add-guardrail` skills (and
  copies), `docs/ENGINE.md` (kind, plan template, skills list), tests
  touching the plan template and the shipped skills.
- Untouched: `core/memory/constitution.md` of this repository, the
  state schema, CLI commands.

## Risks

- **Pattern-based import detection misses or over-matches.** A string
  that looks like an import (in a docstring or a test fixture) could
  trigger; a dynamic import (`importlib.import_module(name)`) is never
  seen. Mitigation: line-anchored patterns, documented limits in
  ENGINE.md, and the violation message shows the exact line so a false
  positive is obvious; out of scope to parse ASTs.
- **Renamed or moved files.** Without rename detection, a moved file's
  every line counts as added and old violations resurface. Mitigation:
  pass `-M` to `git diff`, so a pure rename adds no lines; documented.
- **Resolution guesses wrong for unusual layouts** (namespace packages,
  TS `paths` beyond simple prefixes, Gradle source sets). Mitigation:
  explicit `python_roots`/`jvm_roots`/`aliases`; an unresolved import
  maps to no layer and passes, which is the safe failure for a gate that
  blocks commits — documented so teams add the right roots.
- **The new kind changes two skills' contract tests** at the moment it is
  registered. Mitigation: task A updates both skills in the same commit.
- **A fresh template must never block commits.** The architecture
  document carries no clarification marker; the plan template's new
  section does, like its siblings, and is filled in the plan phase as
  usual.
- **User-owned prose does not update in adopting projects.** The
  quality-drift `.md` is written only when absent, so existing projects
  keep the old wording (including the `mimir` reference) until they edit
  it. Mitigation: the managed yaml's description carries the new
  pointers; ENGINE.md notes it.
- **Public content.** Linked to issue #4: the plan and task list are
  published there as phases are approved.
