# Tasks: architecture-rules

Generated from `specs/architecture-rules/plan.md`. Check off tasks as you
implement them — `gauntlet verdict` checks these boxes against your diff.

Each task is its own commit, run through the `task-loop` skill, and updates
`docs/ENGINE.md` for what it adds in that same commit. Managed scaffold
files are edited in `src/gauntlet/scaffold/` and refreshed here with
`gauntlet init`.

- [x] **A — `import_boundaries` for Python.** `added_lines(root, mode)` in
      `gates.py` from `git diff -U0 -M` over the same range as the other
      rule kinds; new pure `src/gauntlet/boundaries.py` with
      `extract_imports`, `resolve`, `layer_of`, `check` and `validate`
      for Python (absolute, relative, `python_roots`); the
      `import_boundaries` evaluator registered in `_RULE_EVALUATORS` with
      the plan's messages. ENGINE.md: the kind (params, added lines only,
      `-M`, Python resolution, message format, pattern-based limits).
      `verdict-triage` and `add-guardrail` skills list the kind (scaffold
      + copies via `init`).
      **DoD:** `tests/test_boundaries.py` (extraction incl. multi-line
      `from x import (`, resolution, layer matching, validation) and
      `tests/test_import_boundaries_verdict.py` on temp git repos: a
      forbidden import added in a layered file is blocked with
      `file:line: domain imports infrastructure (…)`; the same import in a
      non-layered file, a stdlib/third-party import, an old violation on
      an untouched line, and a pure rename all pass; a relative import
      resolves to its layer; malformed params fail naming the problem.
      Shown with a real `git commit` in a temp repo set up by
      `gauntlet init`: blocked, then passing after the fix.
- [x] **B — JavaScript/TypeScript and Java/Kotlin.** `extract_imports` and
      `resolve` for `.js .jsx .ts .tsx .mjs .cjs` (`from`, side-effect
      `import`, `export … from`, `require`, dynamic `import()`, `import
      type`, multi-line `import { … } from`; relative paths with the
      tried endings and `/index.*`; bare specifiers only via `aliases`)
      and `.java .kt .kts` (`import`, `static`, `.*`, Kotlin `as`, via
      `jvm_roots`). ENGINE.md resolution rules per language.
      **DoD:** unit tests for every listed form and temp-repo verdict
      tests: a TS file in `domain/` importing `../infra/db` is blocked, a
      package import passes, an alias import is resolved and blocked; a
      Kotlin file importing an infrastructure package is blocked and a
      `java.util` import passes.
- [x] **C — architecture template, constitution principle, plan
      section.** `scaffold/user/docs/architecture.md` (Style, Layers
      table, Dependency rule, Where things go, Exceptions; guidance in
      HTML comments, how the table maps to an `import_boundaries` rule;
      no clarification marker); adopter constitution template principle
      8; `render_plan` gains `## Architecture fit` between Approach and
      Affected areas; ENGINE.md's plan template and the `init` ownership
      table.
      **DoD:** `gauntlet init` in a temp repo creates
      `docs/architecture.md` and, after it is edited, reports it `kept`
      and leaves it byte-identical; the fresh project's
      `gauntlet verdict --stage precommit` is not blocked by it;
      `gauntlet refined` in a temp project writes a plan with the
      sections in order; existing plans here are untouched.
- [ ] **D — `architecture-review` skill and quality-drift guardrail.**
      `scaffold/managed/dot-claude/skills/architecture-review/SKILL.md`
      in the shared shape (plan: fill "Architecture fit" from
      `docs/architecture.md`; end of task: imports of changed files vs.
      the layer table, code where the plan said, duplicated logic;
      stop for the user on any exception; empty template → say so);
      scaffold skill tests and `test_init_claude.py` expect it; ENGINE.md
      skills list. Quality-drift guardrail: managed builtin yaml
      description, scaffold user-owned prose, and this repository's
      prose point to `docs/architecture.md`, `import_boundaries` and the
      skill, with no `mimir` reference and a truthful Enforcement section.
      **DoD:** suite passes; `gauntlet init` in a temp repo installs the
      skill; `grep -rn mimir` finds nothing in the scaffold nor in this
      repository's quality-drift files.
- [ ] **E — dogfood on this repository.** `docs/architecture.md` with the
      three layers (cli; command modules; base incl. `boundaries`), and a
      project guardrail pair in `themis/rules/` written with the
      `add-guardrail` skill: kind `import_boundaries`, hard,
      `python_roots: ["src"]`, forbidding base → command/cli and command
      → cli.
      **DoD:** `gauntlet verdict --stage ci` here lists the rule as PASS;
      in a throwaway clone, adding `from gauntlet.cli import app` to
      `src/gauntlet/state.py` (with a test change so the other gates
      pass) is blocked by the rule with its `file:line` message, and
      reverting it lets the commit through — all through the hooks.
