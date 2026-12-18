# Progress: architecture-rules

Handoff record for the `implement` phase. Read this before starting work
on `architecture-rules`; update it after every implemented task (newest
first).

## 2026-12-18 — task E done: dogfood; all `architecture-rules` tasks (A–E) complete

**Done**
- `docs/architecture.md` for this repository: layered style; base
  (`__init__`, state, config, rules, templates, layout, github,
  boundaries), command (phases, verdict, gates, issues, scaffolding,
  plugins), cli; dependencies point down; where things go; no
  exceptions.
- `themis/rules/GR-import-layers.yaml` + `.md`, written with the
  `add-guardrail` skill's steps: kind `import_boundaries`, hard,
  `applies_to.phase: [plan, implement]`, `python_roots: ["src"]`, one
  glob per module file, forbidding base → command/cli and command → cli.

**DoD shown**
- `gauntlet verdict --stage ci` and `--stage precommit` here:
  `[PASS] (hard) GR-import-layers`. A whole-tree check (every line of
  `src/gauntlet/*.py` through `boundaries.check`) found no violation.
- Throwaway clone with hooks from `gauntlet init`: committing
  `from gauntlet.cli import app` in `src/gauntlet/state.py` (with a test
  change) was blocked:
  `src/gauntlet/state.py:18: base imports cli (from gauntlet.cli import app)`;
  after removing it the commit went through. All through the hooks;
  clone deleted.
- Suite: 260 passed.

**Broken, skipped or pending**
- A new module must be added to both the layer table and the rule's
  `layers`; a module in neither is not checked (stated in the
  guardrail's prose).

**Current state**
- All tasks A–E checked. `gauntlet done architecture-rules` is the
  user's call. Commits not pushed.

**Next**
- User: review, push (after `public-push-check`), then `gauntlet done
  architecture-rules`.

## 2026-12-18 — task D done: `architecture-review` skill, quality-drift guardrail

**Done**
- `scaffold/managed/dot-claude/skills/architecture-review/SKILL.md`
  (shared shape, `user-invocable: true`, no guardrail id): reads
  `docs/architecture.md` and stops on an empty template; plan phase
  fills "Architecture fit"; end of task checks every import of changed
  layered files (the verdict sees added lines only), placement against
  the plan and "Where things go", and duplication by search; exceptions
  go to the user and are recorded in the doc's Exceptions section.
- Scaffold skill tests and `test_init_claude.py` expect it; ENGINE.md's
  skills list names it.
- Quality-drift guardrail: managed builtin yaml description, scaffold
  user-owned prose and this repository's prose (byte-identical, as
  `test_scaffold_files_are_byte_exact_copies_of_this_repo_guardrails`
  requires) point to `docs/architecture.md`, `import_boundaries` and the
  skill; `mimir check-greenfield` removed; Enforcement says the
  guardrail is guidance and only a project `import_boundaries` rule is
  checked by the verdict.

**DoD shown**
- Suite: 260 passed.
- Throwaway repo: `gauntlet init` created
  `.claude/skills/architecture-review/SKILL.md`; `grep -rn mimir` found
  nothing there, nor in the scaffold and this repository's
  quality-drift files. Repo deleted.

**Broken, skipped or pending**
- `gauntlet init` here also created the `docs/architecture.md`
  template (untracked); left out of this commit — task E fills and
  commits it.
- Adopting projects keep their old user-owned prose (with the `mimir`
  reference) until they edit it; the managed yaml description carries
  the new pointers (plan risk, accepted).

**Current state**
- A–D checked; E open.

**Next**
- Task E: dogfood — this repository's `docs/architecture.md` and its
  `import_boundaries` guardrail.

## 2026-12-18 — task C done: architecture template, constitution principle, plan section

**Done**
- `scaffold/user/docs/architecture.md` (user-owned, `__PROJECT_NAME__`
  title): Style, Layers table (empty, example in a comment), Dependency
  rule (with how each row maps to an `import_boundaries` rule),
  Where things go, Exceptions; all guidance in HTML comments, no
  clarification marker.
- Adopter constitution template: principle 8, "Code follows
  `docs/architecture.md`". This repository's constitution is untouched.
- `templates.render_plan`: `## Architecture fit` between Approach and
  Affected areas; ENGINE.md's plan template matches; ENGINE.md's
  ownership table lists `docs/architecture.md` as user-owned.
- Tests: scaffold (created once, kept when edited, sections present, no
  marker), constitution principle, plan heading order.

**DoD shown**
- Suite: 257 passed.
- Throwaway repo: `gauntlet init` reported `created docs/architecture.md`;
  after editing it, a second `init` reported `kept` and the file's
  SHA-1 was unchanged; a fresh project's `gauntlet verdict --stage
  precommit` passed (only soft WARNs); `gauntlet refined` wrote a plan
  with Approach, Architecture fit, Affected areas, Risks in that order.
  Existing `specs/*/plan.md` here are untouched (git status). Repo
  deleted.

**Broken, skipped or pending**
- `gauntlet init` was not run in this repository during C, so no
  template copy of `docs/architecture.md` lands here; task E writes the
  real one.

**Current state**
- A, B, C checked; D, E open.

**Next**
- Task D: `architecture-review` skill and the quality-drift guardrail.

## 2026-12-18 — task B done: JavaScript/TypeScript and Java/Kotlin

**Done**
- `boundaries.py`: JS/TS (`from "x"` anywhere on a line — covers
  `import … from`, `import type`, `export … from` and the last line of a
  multi-line import —, side-effect `import "x"`, `require`, dynamic
  `import()`); relative specifiers tried as written, with each ending,
  `.js`→`.ts`/`.tsx`, and `/index.*`; bare specifiers only via
  `aliases` (longest prefix wins). Java/Kotlin (`import`, `static`,
  `.*`, Kotlin `as`): class files under the root and each `jvm_roots`
  folder, shorter prefixes for static members/nested classes, then the
  package folder (`a/b/`), so a Kotlin class in a file of another name
  still resolves to its layer.
- `gates.py`: the `exists` predicate checks folders for candidates
  ending in `/`.
- ENGINE.md: per-language resolution; `jvm_roots` and `aliases`
  described. `add-guardrail` lists the optional params.

**DoD shown**
- Unit tests for every listed form; temp-repo verdict tests: TS
  `domain/` importing `../infra/db` blocked with its `file:line`
  message, `react` import passes, `@/infra/db` alias blocked; Kotlin
  `import com.shop.infra.Session` (class in `Database.kt`) blocked,
  `java.util.UUID` passes. Suite: 254 passed.

**Broken, skipped or pending**
- JVM packages that do not mirror folders are not resolved (documented).

**Current state**
- A and B checked; C–E open.

**Next**
- Task C: `docs/architecture.md` template, adopter constitution
  principle, plan template section.

## 2026-12-18 — task A done: `import_boundaries` for Python

**Done**
- `src/gauntlet/boundaries.py` (new, pure, imports nothing from
  `gauntlet`): `AddedLine`, `extract_imports`, `resolve`, `layer_of`,
  `check`, `validate`. Python only so far: `import a.b as x, c`,
  `from m import n1, n2` (yields `m` and `m.n1`, `m.n2`, so
  `from pkg import mod` reaches `pkg/mod.py`), relative imports,
  `python_roots`.
- `gates.py`: `_diff` helper shared by `diff_text` (unchanged output
  apart from `core.quotePath=false`) and the new `added_lines(root,
  mode)` (`git diff -U0 -M`, fixed `a/`/`b/` prefixes, hunk counters so
  an added line starting with `++` is not mistaken for a header); the
  `import_boundaries` evaluator is registered in `_RULE_EVALUATORS` with
  the plan's messages. The evaluator passes an `exists` predicate (file
  in the working tree), so imports with no existing candidate
  (stdlib/third-party) are ignored — not a guess on paths.
- `AddedLine` lives in `boundaries.py`, not `gates.py` as the plan
  sketched, so the base module never imports the command module.
- `docs/ENGINE.md`: the kind (params, added lines only, `-M`, Python
  resolution, message format, pattern-based limits); "three" → "four"
  checked kinds.
- `verdict-triage` and `add-guardrail` skills list the kind (scaffold,
  copies refreshed with `gauntlet init --no-deps`).
- Tests: `tests/test_boundaries.py`, `tests/test_import_boundaries_verdict.py`.

**DoD shown**
- Suite: 244 passed.
- Throwaway repo set up by `gauntlet init`, with a hard `GR-layers`
  `import_boundaries` rule: a real `git commit` adding
  `from app.infra.db import Session` to `src/app/domain/order.py` was
  blocked by the pre-commit hook with
  `src/app/domain/order.py:1: domain imports infrastructure (from app.infra.db import Session)`;
  after replacing it with a `Protocol` port the commit went through
  (`GR-layers: no forbidden imports in added lines`). Repo deleted.

**Broken, skipped or pending**
- `jvm_roots` and `aliases` are validated but not used yet (task B).
- A namespace package (folder without `__init__.py`) imported as a
  whole is not resolved; listed among the limits in ENGINE.md.

**Current state**
- `architecture-rules` in `implement`; A checked; B–E open.

**Next**
- Task B: JS/TS and Java/Kotlin extraction and resolution.
