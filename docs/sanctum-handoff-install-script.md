# Handoff to Sanctum: `install.sh` / `install.ps1` seed is incomplete

## What happened

During this session, 5 tracked files under `.claude/commands/` (`themis-specify.md`,
`themis-refine.md`, `themis-plan.md`, `themis-tasks.md`, `themis-implement.md`)
were found deleted in the working tree, uncommitted. They were restored with
`git checkout -- .claude/commands/`, so no work was lost — but re-running
`/setup-cli` (`scripts/install.sh`) first was expected to recreate them and
didn't, because the installer never seeded them in the first place.

## Root cause

`scripts/install.sh` and `scripts/install.ps1` each hardcode a "harness base"
seed step (folders + starter files, all `create-only` — skipped if the file
already exists). That seed step is out of sync with what this repo's harness
actually contains today:

| Seeded by the installer today | Exists in the repo but NOT seeded |
|---|---|
| `themis/adr-required.md` | `themis/mvp-sized-tasks.md` |
| `themis/commit-format.md` | `themis/no-quality-drift.md` |
| `themis/large-diff-warning.md` | `themis/sensor-verified-done.md` |
| `core/memory/constitution.md` (v1, no Guardrail scoping section) | `themis/session-handoff.md` |
| | `themis/verify-before-done.md` |
| | `themis/rules/builtin/*.yaml` (all 8 — none are seeded) |
| | `.claude/commands/themis-specify.md` |
| | `.claude/commands/themis-refine.md` |
| | `.claude/commands/themis-plan.md` |
| | `.claude/commands/themis-tasks.md` |
| | `.claude/commands/themis-implement.md` |

Because the seed step is `create-only`, this gap is invisible on a repo that
still has these files — it only surfaces when one goes missing (as happened
here) or on a truly fresh bootstrap, where the installer would produce a
harness with 3 guardrails and no `themis-*` commands instead of the real set.

The constitution template embedded in the installer is also stale relative to
the current `core/memory/constitution.md` (version 2): it's missing the
"Guardrail scoping" section (the `applies_to: {phase, platform, language}`
mechanism on `themis/rules/builtin/*.yaml`, and the rule that skills must
consume guardrails by tag lookup, not by hardcoding a guardrail id).

## Why this belongs to Sanctum, not Gauntlet

Gauntlet's `gauntlet` CLI is explicitly a placeholder (per
`src/gauntlet/cli.py`): the real engine (`specify/refine/plan/tasks/implement/
verdict/hub/atlas/mimir`) lives in the separate Sanctum project. `install.sh`
in this repo is Gauntlet's Install+Settlement-only bootstrap, and its seed
content is meant to mirror what Sanctum's harness actually ships — so fixing
the seed content is Sanctum's call, not something to patch independently from
inside Gauntlet.

## What needs to happen

In both `scripts/install.sh` and `scripts/install.ps1`:

1. Add `create-only` blocks for the 5 missing `themis/*.md` guardrail docs
   and all 8 `themis/rules/builtin/*.yaml` rule files (create the
   `themis/rules/builtin/` directory too).
2. Add `create-only` blocks for the 5 `.claude/commands/themis-*.md` command
   files (create the `.claude/commands/` directory too).
3. Update the embedded constitution template to version 2, including the
   "Guardrail scoping" section, so a fresh bootstrap matches the current
   harness state instead of the original v1 draft.
4. Decide how to keep this seed content from drifting out of sync with the
   real files again going forward (e.g. a check in CI that diffs the
   installer's heredocs against `themis/` and `.claude/commands/`).
