# Progress: init

Handoff record per `GR-session-handoff`. Read this before starting work on
`init`; update it after every implemented task.

## 2026-12-16 — task C done

**Done**
- `scaffold/managed/dot-claude/commands/gauntlet-{specify,refine,plan,tasks,implement}.md`
  rewritten: no `check-greenfield`, `add-guardrail`/`add-skill`,
  `atlas status`, "hub mode" or "Sanctum feature". Instead each wrapper
  points to the guardrails in `themis/rules/` scoped to its phase by
  `applies_to` (constitution: consume guardrails by tag, never by id), and
  `implement` reads `test_coverage_threshold` from `[guardrails]`.
- `scaffold/managed/dot-claude/skills/{spec-cost-tracking,harness-bootstrap}/SKILL.md`
  copied verbatim from this repo.
- `merge_rtk_session_hook` in `scaffolding.py`: the install script's merge,
  but only writes when the hook is missing (reports `created`/`refreshed`/
  `unchanged`), and treats a non-object top level or malformed `hooks` the
  same as unparseable JSON: byte-identical, warning, exit 0.
- `tests/test_init_claude.py` (6 tests). Suite: 68 passed.
- DoD demonstrated with the installed CLI: 30 created incl. exactly the 5
  wrappers + 2 skills + settings with the hook once; 2nd run settings
  `unchanged` and byte-identical; broken settings byte-identical, warning,
  exit 0; grep over the scaffold wrappers finds no removed subcommand.

**Broken, skipped or pending**
- The scaffold `harness-bootstrap` skill still mentions `atlas/` and
  Sanctum; its rewrite is task F (plan step 7).
- This repo's own `.claude/commands/gauntlet-*.md` are still the old
  wording; task D's dogfood run refreshes them from the scaffold.
  `.claude/commands/setup-cli.md` and `atlas-run.md` are not scaffold files
  (F deletes/rewrites them).

**Current state**
- `gauntlet init` now sets up everything the spec lists: `themis/`,
  `core/`, `themis.toml`, `specs/`, git hooks and `.claude/`.

**Next**
- Task D: run `gauntlet init` on this repo, commit what it refreshes,
  drift test, and the `init` section of `docs/ENGINE.md` (mention
  `core.hooksPath`/worktree/subfolder handling from task B).

## 2026-12-16 — task B done

**Done**
- `scaffold/managed/hooks/pre-commit` and `pre-push` with the
  `# Managed by gauntlet init` marker.
- `scaffolding.py`: hooks are written last, into the directory git really
  runs hooks from (`git rev-parse --git-path hooks`), so `core.hooksPath`
  (husky's `.husky/`) and worktrees are honoured. Legacy
  `# Installed by scripts/install.sh`/`.ps1` headers count as Gauntlet's.
  Any other existing hook: neither hook touched, `error:` line, exit 1;
  `--force` replaces it. No repository, or `--path` below the repository
  root: warning, hooks skipped, exit 0. Mode 0755 on POSIX. Reuses
  `gates._run_git`. `InitReport.ok` now derives from `errors`.
- `gauntlet init --force`; `tests/test_init_hooks.py` (12 tests). Suite:
  62 passed.
- DoD demonstrated with the installed CLI on a clone of this repo carrying
  its real legacy hooks: exit 0, both refreshed, no tracked file changed;
  foreign pre-push → exit 1 with both hooks byte-identical; `--force` →
  exit 0, 0755; plain folder → warning, exit 0.

**Broken, skipped or pending**
- Beyond the spec: `core.hooksPath`, worktree and subfolder handling were
  not written in the spec/plan; added because writing to `.git/hooks`
  blindly would install hooks git never runs. Worth a line in ENGINE.md's
  `init` section (task D).
- This repo's own `.git/hooks` still carry the legacy headers; refreshing
  them is task D's dogfood.
- Still open from task A: scaffold README wording (task F); temporary
  `task-diff-sync = "soft"`.

**Current state**
- `gauntlet init` sets up `themis/`, `core/`, `themis.toml`, `specs/` and
  both git hooks; no `.claude/` files yet.

**Next**
- Task C: Claude Code integration (`dot-claude/commands/` wrappers without
  the nonexistent subcommands, settings, `merge_rtk_session_hook`).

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
