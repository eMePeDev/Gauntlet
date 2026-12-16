# Progress: init

Handoff record per `GR-session-handoff`. Read this before starting work on
`init`; update it after every implemented task.

## 2026-12-16 — task F done: all `init` tasks (A–F) complete

**Done**
- `AGENTS.md` rewritten: setup = installer (editable in a checkout) or
  `uv tool install --editable . --force` + `gauntlet init`; macOS
  `ModuleNotFoundError` troubleshooting (both `.pth` locations);
  ENGINE.md maintained here like any doc; managed files edited in
  `src/gauntlet/scaffold/managed/`; lifecycle + progress.md workflow.
- `.claude/commands/setup-cli.md`: new flow, how to read `init`'s report,
  `--force` only with the user's OK; the "keep implementing until the
  hook passes" authorisation removed.
- Scaffold `harness-bootstrap` skill rewritten for both a Gauntlet
  checkout (installer) and an adopting project (`uv tool install
  gauntlet-sdd --from git+…` + `gauntlet init`); scaffold
  `themis/README.md` no longer says install.sh/Sanctum and drops the
  nonexistent `sanctum themis add-guardrail`. Both refreshed here by
  `gauntlet init`.
- Constitution v5 → v6: principle 8 (Gauntlet owns its contract and
  scaffolding; Sanctum at most a one-time seed), `gauntlet verdict`,
  amendment process without `approve-charter`.
- Deleted the three `docs/sanctum-handoff-*.md`; moved the add-guardrail
  request to `docs/backlog/add-guardrail-command.md`, reframed as
  Gauntlet's own backlog.
- DoD: the stale-wording grep over `AGENTS.md core/ .claude/` finds
  nothing; `uv build` wheel holds all 30 scaffold files (7 under
  `dot-claude/`, both extensionless hooks); `gauntlet init` here then
  leaves `git status` clean. Suite: 91 passed.

**Broken, skipped or pending**
- The constitution amendment is in this commit because the approved task
  includes it; per the amendment process it still wants the user's
  explicit approval of the wording.
- Constitution principle 6 (Atlas) and `atlas-run.md` remain (out of this
  spec). `themis.toml` drift (`[mimir]`, `clarified`, mode hub,
  `[hub] workspace_root` local path) and ENGINE.md's rule-pack
  contradiction remain open.
- `install.ps1` never executed (no PowerShell here).
- Temporary `task-diff-sync = "soft"` until issue-sync's first task.

**Current state**
- Feature `init` implemented end to end; every task checked. It is still
  in phase `implement` (there is no `done` phase until issue-sync task A).

**Next**
- issue-sync task A (`gauntlet done`), in whose commit the
  `task-diff-sync` override in `themis.toml` must be removed.

## 2026-12-16 — task E done

**Done**
- `scripts/install.sh` (91 lines, was 1333) and `install.ps1` (73, was
  1330): uv if missing, best-effort rtk, CLI install (`--editable` from
  the checkout when the script's parent `pyproject.toml` names
  `gauntlet-sdd`, else `$HARNESS_SOURCE`), on macOS `chflags nohidden` on
  the tool's `.pth` files, smoke test `gauntlet version`, then
  `"$(uv tool dir --bin)/gauntlet" init`, exiting with its status. No
  heredocs, no `HARNESS_BIN`, no migrations.
- `tests/test_install_scripts.py` (8 tests): `sh`/`dash`/`bash -n`;
  each script under 100 lines, no heredoc/here-string, no
  `themis/`/`.claude/`/`core/` paths, ends in `init` (checked to reject
  the old scripts); `install.sh` run against a fake `uv`: editable inside
  a checkout, `$HARNESS_SOURCE` outside, and exit status = `init`'s.
  Suite: 91 passed.
- DoD demonstrated for real: copy of this repo, `env -i` shell whose PATH
  lacks `~/.local/bin` (only `uv` exposed via a symlink, so the script
  wouldn't re-download uv): exit 0, editable install from the copy,
  `init` ran (2 created = the hooks a fresh clone lacks), `git status`
  clean, `.pth` files show no `hidden` flag. Then reinstalled editable
  from this repo.

**Broken, skipped or pending**
- `install.ps1` was not executed: no PowerShell on this machine. Only the
  static test covers it; needs a run on Windows (or `pwsh`).
- `install.ps1` has no `.pth` hidden-flag step (macOS-only problem) and
  cannot fail on rtk.
- The `uv` installer's own PATH warning shows when `~/.local/bin` is not
  on PATH; harmless (`update-shell` fixes new shells).
- Still open: AGENTS.md / setup-cli.md / harness-bootstrap wording, the
  constitution amendment, sanctum-* docs cleanup (all task F); temporary
  `task-diff-sync = "soft"`.

**Current state**
- Installing now means: run `scripts/install.sh` (or `.ps1`) from the
  project to set up; everything else is `gauntlet init`. The old
  installers can no longer overwrite `docs/ENGINE.md`.

**Next**
- Task F: self-description and governance (AGENTS.md, setup-cli.md,
  harness-bootstrap skill in the scaffold, constitution v6, delete the
  sanctum handoff docs, move the add-guardrail request to docs/backlog/,
  `uv build` archive check).

## 2026-12-16 — task D done

**Done**
- Ran `gauntlet init` on this checkout: `refreshed` the 5
  `.claude/commands/gauntlet-*.md` wrappers and both git hooks (legacy
  header → managed marker); constitution, `themis.toml` and guardrail
  prose `kept`. Second run: 20 unchanged, 11 kept, no new changes.
- `tests/test_scaffold_drift.py` replaces `tests/test_install_scripts.py`
  (deleted): one test per managed scaffold file (hooks excluded) against
  its committed copy, plus a test that a hand-edited wrapper is caught.
  Probed for real: appending a line to `.claude/commands/gauntlet-plan.md`
  failed exactly that file's test. Suite: 83 passed.
- `docs/ENGINE.md`: new `gauntlet init` section (ownership classes table,
  `dot-` mapping, settings merge, hook rules incl. `core.hooksPath`/
  worktrees/subfolder, output format, exit codes); intro and Independence
  section no longer describe it as regenerated by install.sh; dropped the
  "subcommands don't exist yet" closing note; wrapper table says the
  wrappers come from `gauntlet init`.

**Broken, skipped or pending**
- Until task E, running `scripts/install.sh`/`.ps1` would still overwrite
  `docs/ENGINE.md`, the wrappers (old wording) and the hooks (legacy
  header). Don't run the installers until E lands; `gauntlet init` would
  repair the wrappers/hooks, but ENGINE.md would need `git checkout`.
- `AGENTS.md` still says ENGINE.md is re-synced by install.sh and must
  never be hand-edited: contradicts this task until F rewrites it.
- The ENGINE.md rule-pack contradiction is still open (out of this spec).
- Temporary `task-diff-sync = "soft"` still in place.

**Current state**
- This repo is set up by its own `gauntlet init`; managed copies here are
  guarded by the drift test.

**Next**
- Task E: thin installers (uv if missing, best-effort rtk, CLI install —
  editable inside a checkout, `chflags nohidden` on macOS, `gauntlet
  version` smoke test — then `"$(uv tool dir --bin)/gauntlet" init`).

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
