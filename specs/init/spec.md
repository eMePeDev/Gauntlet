# Feature Specification: init

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

Gauntlet owns its own scaffolding. A native `gauntlet init` command sets up
a project for the harness (folders, guardrails, constitution, `themis.toml`,
git hooks, Claude Code commands and skills) from files shipped inside the
`gauntlet` package. `scripts/install.sh`/`install.ps1` shrink to a thin
machine-level installer (uv, the `gauntlet` CLI, optionally rtk, then
`gauntlet init`), and the ongoing Sanctum sync of generated files ends.

### Why

Today Sanctum's `sanctum-deploy` regenerates ~2,660 lines of install
scripts that carry heredoc copies of every builtin guardrail, the Claude
Code commands/skills, `docs/ENGINE.md` and the git hooks. Gauntlet may not
edit any of it, so every defect becomes a handoff to Sanctum (four
`docs/sanctum-*.md` so far), the scripts duplicate files already committed
in `themis/` (a dedicated drift test, `tests/test_install_scripts.py`,
exists only to keep the two copies equal), and they carry migration code
for guardrail layouts that moved twice. Meanwhile the only things a
developer who clones or forks Gauntlet — or adopts it in their own
project — actually lacks are the installed CLI and the unversioned
`.git/hooks/`. That is the standard `uv tool install …` + `gauntlet init`
pattern, and it needs no generator in the loop.

## User Scenarios

- **Adopting Gauntlet in an existing project.** A developer runs
  `uv tool install git+https://github.com/eMePeDev/Gauntlet.git`, then
  `gauntlet init` in their repo. It creates `core/`, `specs/`, `themis/`
  with the builtin guardrails, a draft constitution named after the
  project, `themis.toml`, git hooks and `.claude/commands/` +
  `.claude/skills/`, then prints what it created, what it refreshed and
  what it left alone. Their next commit runs `gauntlet verdict`.
- **Cloning or forking Gauntlet itself.** The harness files are already
  committed; the developer runs `./scripts/install.sh` (or
  `uv tool install --editable .` followed by `gauntlet init`), which only
  installs the CLI and the git hooks — every committed file is either
  untouched (user-owned) or rewritten byte-identically (managed).
- **Upgrading.** After `uv tool upgrade gauntlet-sdd`, re-running
  `gauntlet init` refreshes the managed files (builtin guardrail YAML,
  commands, skills, hooks, `themis/README.md`) to the new release's
  versions and never touches the constitution, guardrail prose,
  project-authored guardrails, `themis.toml` or `core/state.json`. The
  developer reviews the refresh as an ordinary diff and commits it.
- **No git repository yet.** `gauntlet init` in a folder without `.git/`
  sets up everything else, skips the hooks, and says to run `git init`
  and re-run `gauntlet init`.
- **Repository already has its own git hooks** (husky, pre-commit, a
  hand-written script). `gauntlet init` finds a `pre-commit` or
  `pre-push` hook it did not write, changes nothing in `.git/hooks/`,
  exits `1` and says to re-run with `--force` to replace it (after
  folding the old hook's checks elsewhere). A silently ungated repo is
  worse than a loud failure. Every other file is still set up before the
  hook check fails.

## Functional Requirements

1. **Command.** `gauntlet init [--path <root>] [--name <project-name>] [--force]`,
   following `docs/ENGINE.md`'s conventions: `--path` defaults to `.`,
   exit `0` on success, exit `1` on any failure with a message naming the
   cause and the command that fixes it. `--name` defaults to the root
   folder's name.
2. **Single source of truth.** Every file `init` writes comes from package
   data under `src/gauntlet/scaffold/`, read with `importlib.resources`.
   No file content lives inside `scripts/install.sh`/`install.ps1` or in
   Python string literals.
3. **Two ownership classes**, decided per file and listed in one manifest
   in the package:
   - **User-owned — create-only**, never overwritten once present:
     `core/memory/constitution.md` (with the project name substituted),
     `themis.toml` (matching `docs/ENGINE.md`'s schema: `mode =
     "standalone"`, `require_approval = ["specify", "refined", "planned",
     "tasks"]`, `[guardrails] test_coverage_threshold`), and each builtin
     guardrail's prose `themis/rules/GR-*.md`.
   - **Managed — always refreshed** to the installed release's version:
     `themis/rules/builtin/GR-*.yaml`, `themis/README.md`,
     `.claude/commands/gauntlet-*.md`, `.claude/skills/*/SKILL.md`, and the
     git hooks.
   Directories created when missing: `core/memory/`, `specs/`,
   `themis/rules/builtin/`.
4. **Never touched by `init`:** `core/state.json` (the engine creates it on
   first write), `specs/**`, and any project-authored guardrail
   (`themis/rules/*.yaml` with no `builtin/` counterpart).
5. **Git hooks.** When `.git/` exists, write `.git/hooks/pre-commit`
   (`gauntlet verdict --stage precommit`) and `pre-push` (`gauntlet
   verdict --stage prepush`), executable, each carrying a marker line
   identifying it as Gauntlet-managed so later runs recognise it.
   Without `.git/`, skip them with a warning; the command still exits `0`.
   If either hook exists without that marker, leave both hooks untouched
   and exit `1` naming the file and `gauntlet init --force`; with
   `--force`, replace them. `--force` affects only these hooks, never
   user-owned files.
6. **Idempotent.** A second run with no package change modifies no file
   (byte-identical output, no rewrite of an unchanged file).
7. **Report.** One line per file: `created`, `refreshed`, `unchanged` or
   `kept` (user-owned and already present), then a summary line.
8. **Claude Code settings.** The rtk `SessionStart` hook merge into
   `.claude/settings.json` that `install.sh` does today moves into `init`,
   unchanged in behaviour: merged only if absent, the file skipped with a
   warning (not an error) when it does not parse, written atomically.
9. **Thin installers.** `scripts/install.sh` and `install.ps1` keep only
   machine-level work: install uv if missing, `uv tool install` the CLI
   from `HARNESS_SOURCE` (default: this repo's GitHub URL), best-effort
   rtk, then run `gauntlet init`. Target: under ~100 lines each, no
   heredoc file contents.
10. **This repo dogfoods it.** Running `gauntlet init` on Gauntlet's own
    checkout leaves `git status` clean. `tests/test_install_scripts.py`
    is replaced by a test asserting that the committed `themis/rules/
    builtin/`, `themis/README.md`, `.claude/commands/` and
    `.claude/skills/` equal the package's scaffold.
11. **Self-description follows.** `AGENTS.md`, the `harness-bootstrap`
    skill and `.claude/commands/setup-cli.md` describe the new flow
    (`uv tool install` + `gauntlet init`). `setup-cli.md`'s instruction to
    keep implementing the engine until the hook passes is removed, since
    the engine now exists.
12. **Cross-platform.** `init` is pure Python (no shell), so it behaves the
    same on macOS, Linux and Windows; hook files use LF line endings and
    `#!/usr/bin/env sh`, which Git for Windows runs.
13. **Tests travel with it:** a temp-dir test per ownership class (create,
    keep, refresh), the no-`.git` path, the existing-hook path from User
    Scenarios, idempotency (second run reports everything `unchanged` or
    `kept`), and the settings merge including an unparseable file.

## Relationship with Sanctum

Decided 2026-12-16. Sanctum becomes a one-time seed generator for *new*
harnesses and stops regenerating anything in Gauntlet:

- `docs/ENGINE.md` becomes a Gauntlet-owned, hand-editable document. The
  "never hand-edit, re-synced by install.sh" rule in `AGENTS.md` is
  dropped, and contract gaps (such as its contradiction on loading
  builtin rule packs) are fixed here directly instead of via handoffs.
- Improvements to Sanctum's defaults reach Gauntlet only as ordinary,
  reviewed PRs to `src/gauntlet/scaffold/`.
- The constitution is amended (version bump, then `approve-charter` once
  it exists) with a principle recording that Gauntlet owns its contract
  and its scaffolding and never depends on Sanctum. The "Independence from
  Sanctum" principle the install script's constitution template carries
  as principle 9 — absent from this repo's v5 constitution, which stops
  at principle 7 — is rewritten to that effect.
- The existing `docs/sanctum-*.md` handoffs are closed out: each is either
  resolved by this feature or turned into Gauntlet work.

## Out of Scope

- Hub mode / multi-module projects (`[hub]`, `specify --modules`,
  `tasks-add`): `init` writes a standalone `themis.toml` only.
- `atlas/`, mimir-style guardrail authoring (`add-guardrail`) and
  `check-greenfield`: the command wrappers stop mentioning subcommands
  `gauntlet` does not have, but implementing them is separate work.
- Charter approval (`charter` / `approve-charter`) and any change to the
  engine phases or verdict gates.
- Migration code for the pre-`GR-` / root-of-`themis/` guardrail layouts:
  the only checkout that ever had them is this one, already migrated.
- Renaming the `themis/` directory or `themis.toml`.
- Publishing `gauntlet-sdd` to PyPI; installation stays from git.

## Open Questions

- None. Both open decisions were settled on 2026-12-16: an existing
  third-party git hook makes `init` refuse (exit 1, `--force` to
  replace), and Sanctum becomes a one-time seed generator, with Gauntlet
  owning `docs/ENGINE.md` and its scaffolding.
