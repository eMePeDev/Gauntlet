# Implementation Plan: init

**Depends on:** `specs/init/spec.md` (refined and approved)

## Approach

Move every file the install scripts embed today into package data, add
one small module that applies it to a project, wire `gauntlet init` into
the CLI, make this repo consume its own scaffold, and only then cut the
installers down. Until the last step the old `install.sh`/`.ps1` keep
working unchanged, so nothing is broken mid-way.

1. **Scaffold package data** (`src/gauntlet/scaffold/`). The two
   ownership classes of FR3 are two directories; the directory a file
   sits in *is* its ownership (this pair of trees is the single manifest
   FR3 asks for — no separate list to keep in sync):
   - `scaffold/user/` — create-only: `core/memory/constitution.md`,
     `themis.toml`, `themis/rules/GR-*.md` (the 9 builtin guardrails'
     prose).
   - `scaffold/managed/` — always refreshed: `themis/README.md`,
     `themis/rules/builtin/GR-*.yaml`, `dot-claude/commands/gauntlet-*.md`,
     `dot-claude/skills/{spec-cost-tracking,harness-bootstrap}/SKILL.md`,
     `hooks/pre-commit`, `hooks/pre-push`.

   Paths mirror the target tree, except that a leading `dot-` segment
   maps to `.` (`dot-claude/` → `.claude/`) so no build tool or OS
   treats package data as hidden, and `hooks/*` maps to `.git/hooks/*`.
   The only substitution is `__PROJECT_NAME__` (constitution, `themis.toml`);
   plain `str.replace`, consistent with `templates.py` (no Jinja2).
   Hatchling already ships every file under `src/gauntlet/` because
   `pyproject.toml` lists that directory as the package, so no build
   config changes are expected (verified in step 7).

   Contents come from today's committed files, with three deliberate
   edits:
   - **Constitution for adopters.** The install script's template opens
     with an "Identity" section saying the project *is* the harness, and
     ends with "Independence from Sanctum" — both true only of Gauntlet.
     The scaffold constitution drops those two, and the Atlas principle
     (Gauntlet has no `atlas` command; telling adopters to use one would
     be a rule nobody can follow). It keeps specify-before-build, no
     unresolved unknowns, tests travel with code, binding verdict,
     guardrails first, scope discipline, design-for-the-whole-team, the
     guardrail-scoping section and the amendment process — renumbered,
     with `requires_tests: true`, `version: 1`.
   - **`themis.toml` per `docs/ENGINE.md`'s schema**: `mode =
     "standalone"`, `require_approval = ["specify", "refined", "planned",
     "tasks"]`, empty `[gates]`, `[assistants] enabled = ["claude-code"]`,
     `[guardrails] test_coverage_threshold = 80.0`.
   - **Command wrappers that only name real subcommands.** The five
     `gauntlet-*.md` wrappers lose their references to `gauntlet themis
     check-greenfield`, `add-guardrail`/`add-skill` and `atlas status`
     (none exist; spec Out of Scope), and their "Sanctum feature"
     descriptions become "feature".

2. **The init module** (`src/gauntlet/scaffolding.py`; not `init.py`, to
   avoid reading as a package initialiser).
   - `iter_scaffold()` walks both trees with `importlib.resources.files`
     and yields `(target_path, content: bytes, ownership)`.
   - `apply_scaffold(root, project_name, force) -> InitReport` writes
     each file as bytes (so line endings stay LF on every OS, FR12),
     only when absent (user) or different (managed), and records
     `created` / `refreshed` / `unchanged` / `kept` per path. It creates
     parent directories as it goes, plus the empty `specs/`.
   - **Hooks**, after every other file, so a hook refusal never leaves
     the rest half-done (spec scenario):
     - no `.git/` → skip with a warning, report stays successful;
     - each managed hook carries the marker line
       `# Managed by gauntlet init — re-run \`gauntlet init\` to refresh.`;
     - an existing hook counts as Gauntlet's if it has that marker **or**
       the legacy `# Installed by scripts/install.sh` /
       `# Installed by scripts/install.ps1` header — otherwise every
       project bootstrapped by the old installers, this repo included,
       would be refused on its first `init`;
     - any other existing hook → touch neither hook, mark the report as
       failed naming the file and `gauntlet init --force`; `--force`
       overwrites them;
     - `chmod 0o755` on POSIX (no-op on Windows; Git for Windows runs
       `#!/usr/bin/env sh` hooks).
   - **Claude Code settings** (FR8): `merge_rtk_session_hook(root)` is the
     install script's Python snippet moved verbatim into a function:
     append the rtk `SessionStart` hook only if absent; on unparseable
     JSON leave the file untouched and add a warning; write via temp file
     + `replace`. The report lists it like any managed file.
   - **Version-skew warning.** `init` applies the scaffold of the
     *installed* package, not of the folder it runs in. When `root` is
     itself a Gauntlet checkout (its `pyproject.toml` names
     `gauntlet-sdd`) but the imported `gauntlet` package does not live
     under `root/src/`, the managed files would be refreshed to whatever
     release happens to be installed — possibly older than the clone,
     silently reverting wrappers and guardrails. In that case `init` adds
     a warning naming both locations and the fix (`uv tool install
     --editable . --force`) before the file list. A warning, not a
     failure: the refresh still shows up as an ordinary git diff, and
     adopters (whose root is not a Gauntlet checkout) never see it.
   - `InitReport` holds the per-file lines, warnings and an `ok` flag;
     formatting lives next to it, as `verdict.py` does for `GateResult`.

3. **CLI** (`src/gauntlet/cli.py`). `gauntlet init [--path .] [--name
   <folder name>] [--force]`: calls `apply_scaffold`, prints one line per
   file plus `Init: N created, N refreshed, N unchanged, N kept`, exits
   `1` when the report is not `ok`.

4. **Contract** (`docs/ENGINE.md`). Now Gauntlet-owned: drop the
   "regenerated by install.sh" framing, add a `gauntlet init` section
   stating the ownership classes, hook rules and exit codes above, and
   add `init` to the wrapper table's surroundings as the setup command.
   Fixing the rule-pack contradiction is left for its own change (it
   alters verdict behaviour, which this spec excludes).

5. **Dogfood** (FR10). Run `gauntlet init` on this checkout and commit
   whatever it refreshes (the rewritten wrappers, mainly). Expected
   `kept`: constitution, `themis.toml`, guardrail prose — this repo's
   own constitution and `themis.toml` are not replaced by the adopter
   versions. Then a second run must report only `unchanged`/`kept` and
   `git status` must be clean. Replace `tests/test_install_scripts.py`
   with `tests/test_scaffold_drift.py`: every managed scaffold file
   equals its committed copy in this repo (hooks excluded — `.git/` is
   not versioned).

6. **Thin installers** (FR9). `scripts/install.sh` and `install.ps1`
   keep: install uv if missing, best-effort rtk, then install the CLI —
   `uv tool install --editable --force <checkout>` when the script sits
   inside a Gauntlet checkout (its parent's `pyproject.toml` names
   `gauntlet-sdd`; this removes the "remember to reinstall editable"
   step from `AGENTS.md`), otherwise `uv tool install --force
   "$HARNESS_SOURCE"` (default: the GitHub URL) — then run `gauntlet
   init` in the current directory and exit with its status.
   - **Call the binary by absolute path.** `uv tool update-shell` only
     affects *new* shells, so on a fresh machine `gauntlet` is not yet on
     this script's `PATH`. Resolve it with `"$(uv tool dir --bin)/gauntlet"`
     (`gauntlet.exe` under `uv tool dir --bin` in `install.ps1`) and run
     `init` through that path; fail with a clear message if it is
     missing after the install.
   - **macOS hidden `.pth` guard.** An editable install works through a
     `.pth` file in the tool's environment, and macOS can set the
     `hidden` flag on it; Python 3.13+ skips hidden `.pth` files, so the
     `gauntlet` command — and with it the pre-commit hook — fails with
     `ModuleNotFoundError: gauntlet` (seen on this repo's `.venv` on
     2026-12-16). On Darwin, after an editable install, run
     `chflags nohidden` on `$(uv tool dir)/gauntlet-sdd/lib/python*/site-packages/*.pth`,
     then smoke-test with `gauntlet version` before running `init`.
     Best-effort: a failure here is reported, not fatal, since the smoke
     test catches the real problem.
   No heredocs,
   no `HARNESS_BIN` aliasing, no layout migrations. A small test keeps
   `sh -n scripts/install.sh` and asserts neither script embeds file
   contents (no `<<'…_EOF'` / here-strings writing into `themis/`,
   `.claude/` or `core/`).

7. **Self-description and governance** (FR11 + Relationship with
   Sanctum).
   - `AGENTS.md`: setup is `./scripts/install.sh` (or `uv tool install
     --editable . --force` + `gauntlet init`); ENGINE.md is edited here
     like any doc; Sanctum is no longer a source of files; and a
     troubleshooting note for `ModuleNotFoundError: gauntlet` on macOS
     (hidden `.pth`, fixed with `chflags nohidden` on the tool's and the
     project `.venv`'s `site-packages/*.pth`).
   - `.claude/commands/setup-cli.md`: describe the new flow; delete the
     "keep implementing until the hook passes" authorisation.
   - `harness-bootstrap` skill (scaffold copy, refreshed into the repo by
     re-running init): Step 2 becomes "run the installer, which ends in
     `gauntlet init`".
   - Constitution amendment for this repo (v5 → v6): new principle
     "Gauntlet owns its contract and its scaffolding; Sanctum is at most
     a one-time seed and never a dependency or a source of regenerated
     files"; principle 4's `themis verdict` → `gauntlet verdict`; the
     amendment process line drops the nonexistent `themis
     approve-charter` in favour of "edit, then approve deliberately".
   - `docs/sanctum-*.md`: delete the three handoffs this feature makes
     moot (install-script seed, guardrail `.md` location, setup-cli
     autonomy) — the decision is recorded in the spec and constitution;
     move the add-guardrail feature request to
     `docs/backlog/add-guardrail-command.md` as Gauntlet's own backlog.
   - Before closing, build the wheel once (`uv build`) and confirm the
     scaffold files, `dot-claude/` included, are inside it.

### Suggested task slices (for `gauntlet tasks init`)

Each is a vertical slice that leaves the repo working, per
`GR-mvp-sized-tasks`, and gets its own commit per `GR-commit-per-flow`:

- **A** — steps 1–3 for the `themis/` + `core/` + `themis.toml` files:
  `gauntlet init` creates/keeps/refreshes them with the report,
  idempotency and the version-skew warning, tested on temp dirs.
- **B** — hooks: marker, legacy-header recognition, foreign-hook refusal
  and `--force`, no-`.git` warning; tests for each path.
- **C** — Claude Code: rewritten command wrappers, skills, settings
  merge (including the unparseable-file case).
- **D** — dogfood + drift test (step 5) and the `init` section of
  `docs/ENGINE.md` (step 4).
- **E** — thin installers and their test (step 6), including the
  absolute-path call and the macOS `.pth` guard; demonstrated by running
  `./scripts/install.sh` in a fresh shell whose `PATH` lacks
  `~/.local/bin`.
- **F** — self-description, constitution amendment, handoff close-out,
  wheel check (step 7).

## Affected areas

- New: `src/gauntlet/scaffold/` (package data), `src/gauntlet/scaffolding.py`,
  `tests/test_scaffolding.py`, `tests/test_scaffold_drift.py`,
  `docs/backlog/add-guardrail-command.md`.
- Changed: `src/gauntlet/cli.py` (new `init` command only),
  `scripts/install.sh`, `scripts/install.ps1` (~1,330 → under ~100 lines
  each), `docs/ENGINE.md`, `AGENTS.md`, `core/memory/constitution.md`,
  `.claude/commands/gauntlet-*.md` and `setup-cli.md`,
  `.claude/skills/harness-bootstrap/SKILL.md`.
- Removed: `tests/test_install_scripts.py` (superseded),
  `docs/sanctum-feature-request-add-guardrail-command.md` (moved),
  `docs/sanctum-handoff-{install-script,guardrail-md-location,setup-cli-autonomy}.md`.
- Untouched: the engine phases and verdict gates (`state.py`,
  `phases.py`, `gates.py`, `verdict.py`, `rules.py`, `config.py`),
  `core/state.json` handling, `specs/**`, this repo's `themis.toml`,
  `.claude/commands/atlas-run.md`.

## Risks

- **Hooks are extensionless, so the verdict counts them as source.**
  Any commit touching `scaffold/managed/hooks/*` needs a test path in
  the same commit (`constitution-compliance`). Every slice above ships
  with its tests, so this is expected, but don't split hook files from
  their tests across commits.
- **Package data silently missing from the wheel.** Editable installs
  read straight from `src/`, so tests would pass even if the built wheel
  lacked `scaffold/`. A throwaway wheel built on 2026-12-16 with dummy
  `scaffold/managed/dot-claude/commands/*.md` and extensionless
  `scaffold/managed/hooks/pre-commit` files contained both, with no
  build config change. Still re-checked for real by the `uv build` +
  archive listing in step 7; if hatchling ever drops
  anything, add an explicit `[tool.hatch.build.targets.wheel]` include
  rather than renaming files again.
- **`gauntlet` not on `PATH` right after installing.** `uv tool
  update-shell` edits shell profiles, which only new terminals read, so
  a bare `gauntlet init` at the end of the installer would fail with
  "command not found" on exactly the fresh machines it exists for.
  Mitigated by calling the binary through `uv tool dir --bin` (step 6)
  and demonstrated in slice E with a `PATH` that lacks it.
- **Installed version older than the checkout.** `init` refreshes
  managed files from the installed package, so a stale global install
  run inside a newer clone or fork would silently revert wrappers and
  guardrails. Mitigated by the installer's editable install inside a
  checkout (step 6) and by the version-skew warning (step 2); the
  remaining exposure is someone running a stale `gauntlet init` by hand
  and committing the diff without reading it.
- **macOS hides the editable install's `.pth`.** Python 3.13+ skips
  `.pth` files carrying the `hidden` flag, which breaks the `gauntlet`
  command and therefore the pre-commit hook (observed on this repo's
  `.venv`, where the flag came back after being cleared). The
  installer's `chflags nohidden` + `gauntlet version` smoke test (step 6)
  covers installs it performs; a flag set later by the OS is not
  covered, so `AGENTS.md` documents the symptom and the one-line fix.
- **Refusing on the first `init` of existing installs.** Covered by
  recognising the legacy install-script headers; the dogfood step on
  this repo, whose hooks carry exactly that header, is the live check.
- **Refresh overwrites local edits to managed files.** By design (FR3),
  but surprising to someone who tweaked a wrapper. The report names
  every `refreshed` file and the change shows up as an ordinary git
  diff before commit; `AGENTS.md` and `themis/README.md` say managed
  files are edited in `src/gauntlet/scaffold/`, not in place.
- **Adopter constitution diverges from Gauntlet's own.** Intentional
  (different projects), but principle wording can drift. The drift test
  deliberately excludes user-owned files; keep the shared principles
  textually identical by editing both when either changes.
- **Sanctum regenerates the installers anyway.** If `sanctum-deploy` is
  re-run against this repo it would restore the ~1,330-line scripts.
  The constitution amendment and `AGENTS.md` make that a visible
  policy violation, and the installer test fails on embedded file
  contents, so it cannot slip in unnoticed.
- **Commits stay blocked while this plan or its tasks carry markers.**
  `clarifications-resolved` scans all of `specs/`; finish each phase
  document before committing anything else.
