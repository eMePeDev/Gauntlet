# Progress: architecture-rules

Handoff record for the `implement` phase. Read this before starting work
on `architecture-rules`; update it after every implemented task (newest
first).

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
