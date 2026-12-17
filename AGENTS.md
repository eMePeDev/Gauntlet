# AGENTS.md

Instructions for any AI agent (or human) picking up work in this repo cold.

## What this repo is

Gauntlet is a spec-driven-development harness. Its `gauntlet` CLI is the
SDD engine (specify/refine/plan/tasks/implement/verdict) this team runs
day to day, and `gauntlet init` sets a project up for it: guardrails,
constitution, `themis.toml`, git hooks and the `.claude/` commands and
skills, all shipped inside the CLI package (`src/gauntlet/scaffold/`).
`scripts/install.sh`/`install.ps1` only install the CLI and then run
`gauntlet init`.

Sanctum, a sibling project, seeded this harness once. It is not a
dependency and no longer a source of files: Gauntlet owns its engine, its
contract and its scaffolding (`core/memory/constitution.md`, principle 8).

## Setting up

From a clone of this repo:

```bash
./scripts/install.sh          # macOS/Linux; scripts\install.ps1 on Windows
```

Inside a Gauntlet checkout the installer installs the CLI **editable**, so
the `gauntlet` on `PATH` — the one the git hooks and `.claude/commands`
wrappers call — always runs this working tree's `src/gauntlet/`. The
manual equivalent is `uv tool install --editable . --force` followed by
`gauntlet init`. Re-running either is always safe.

**Troubleshooting `ModuleNotFoundError: No module named 'gauntlet'` on
macOS.** An editable install works through a `.pth` file, macOS sometimes
sets the `hidden` flag on it, and Python 3.13+ skips hidden `.pth` files.
Clear it on both environments that use one:

```bash
chflags nohidden "$(uv tool dir)"/gauntlet-sdd/lib/python*/site-packages/*.pth
chflags nohidden .venv/lib/python*/site-packages/*.pth
```

## The contract: `docs/ENGINE.md`

`docs/ENGINE.md` is the authoritative contract for what `gauntlet` does:
`core/state.json` schema, the `spec.md`/`plan.md`/`tasks.md` templates,
preconditions and behaviour of every command (`init` included), verdict
gate logic, `themis.toml` schema. **When implementing any part of the
engine, `docs/ENGINE.md` is ground truth;** if anything else here
disagrees with it, it wins. It is maintained in this repo like any other
document: change it in the same commit as the behaviour it describes, and
fix gaps in it directly.

## Managed files are edited in the scaffold

Some files in this repo are copies that `gauntlet init` manages:
`themis/README.md`, `themis/rules/builtin/*.yaml`,
`.claude/commands/gauntlet-*.md`, `.claude/skills/*/SKILL.md`. Edit them
in `src/gauntlet/scaffold/managed/` (`dot-claude/` there is `.claude/`
here), then run `gauntlet init` to refresh the copies here.
`tests/test_scaffold_drift.py` fails when the two disagree. User-owned
files (`core/memory/constitution.md`, `themis.toml`,
`themis/rules/GR-*.md`) are edited in place: `init` never overwrites them.

## How to do the work

Every change is a feature that goes through the lifecycle with `gauntlet`
itself (`/gauntlet-specify` … `/gauntlet-implement`); approvals
(`refined`, `planned`, `approve`) are the user's call, never an agent's.
`specs/<feature-id>/` holds each feature's spec, plan, tasks, cost and
progress — check which features are in `implement` (`core/state.json`)
and read their `progress.md` before starting.

The `task-loop` skill (`.claude/skills/task-loop/`) walks one task
through all of the steps below; use it for every task.

1. Find the next unchecked task in the feature's `tasks.md`.
2. Implement it in `src/gauntlet/`, matching `docs/ENGINE.md` exactly for
   anything it specifies (templates, JSON shape, gate logic, exit codes,
   messages).
3. Demonstrate the task's own DoD — actually run the command, don't just
   write code and assume it works.
4. Update the feature's `progress.md` (`GR-session-handoff`) and check the
   task's box in `tasks.md`.
5. Commit — **one commit per finished task**, per `GR-commit-per-flow`:
   never bundle two tasks into one commit, never split one task across
   several. This applies to all commits in this repo. Never bypass the
   hooks (`--no-verify`); when a gate blocks, fix the cause or adjust the
   gate deliberately in `themis.toml`.
6. Before any push, run the `public-push-check` skill: this repository
   (`eMePeDev/Gauntlet`) is public, and so are the issues `gauntlet sync`
   writes to.

## Guardrails

`themis/rules/` holds this project's guardrails — built-in ones
(`themis/rules/builtin/*.yaml`, shipped by `gauntlet init`, paired with
`themis/rules/GR-*.md`) and ones authored directly in this project
(`themis/rules/GR-*.yaml` with no `builtin/` counterpart, e.g.
`GR-commit-per-flow`). Read `themis/README.md` for the full schema and
scoping mechanism (`applies_to`: phase/platform/language) before adding a
new one. `core/memory/constitution.md` is the project's binding process
rules — read it too; it's short.
