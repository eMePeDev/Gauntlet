# Progress: init

Handoff record per `GR-session-handoff`. Read this before starting work on
`init`; update it after every implemented task.

## 2026-12-16 — task A done (`27a61c3`)

**Done**
- `src/gauntlet/scaffold/user/`: adopter constitution (`__PROJECT_NAME__`,
  `version: 1`, no Identity / Atlas / Sanctum-independence principles),
  `themis.toml` per `docs/ENGINE.md`'s schema, the 9 builtin guardrails'
  prose `themis/rules/GR-*.md`.
- `src/gauntlet/scaffold/managed/`: `themis/README.md`,
  `themis/rules/builtin/GR-*.yaml`.
- `src/gauntlet/scaffolding.py`: `iter_scaffold`, `apply_scaffold`,
  `InitReport` (created / refreshed / unchanged / kept), `dot-` → `.`
  path mapping (unused until task C), `version_skew_warning`.
- `gauntlet init [--path] [--name]` in `cli.py`; `tests/test_scaffolding.py`
  (11 tests). Full suite: 50 passed.
- DoD demonstrated with the installed CLI on a temp dir (22 created; second
  run 10 unchanged + 11 kept with identical mtimes; edited constitution
  kept, edited README refreshed; skew warning inside a checkout copy).

**Broken, skipped or pending**
- `--force` is not wired yet (`InitReport.ok` is always true); it arrives
  with the hooks in task B.
- The scaffold `themis/README.md` is a verbatim copy of this repo's and
  still says builtin YAML is "re-synced by `scripts/install.sh`" — stale
  once task E lands; fix its wording in task F (and keep this repo's copy
  equal, or task D's drift test fails).
- This handoff record was written after the task-A commit, not before it:
  the guardrail was missed during the task and caught right after.
- Temporary override still in place: `themis.toml` has
  `task-diff-sync = "soft"` until the first `issue-sync` task is checked.

**Current state**
- `gauntlet init` works end to end for `themis/`, `core/`, `themis.toml`
  and `specs/`; no hooks, no `.claude/` files yet. Old
  `scripts/install.sh`/`.ps1` untouched and still working.
- Editable tool install in use (`uv tool install --editable . --force`);
  the project `.venv`'s `.pth` files needed `chflags nohidden` again this
  session.

**Next**
- Task B: `scaffold/managed/hooks/pre-commit`/`pre-push` with the managed
  marker, legacy install-script headers recognised, foreign hook → exit 1
  unless `--force`, no `.git/` → warning. Hook files ship in the same
  commit as their tests.
