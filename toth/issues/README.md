# Module: issues

## Responsibility

`src/gauntlet/issues.py`: what a feature's GitHub issue should look like
(the Gauntlet block, the phase label, the plan comment, open or closed)
and the reconcile that sends only the writes that differ. It never
decides when to sync, and never calls `gh` except through `github`.

## Entry points

- `src/gauntlet/issues.py::reconcile` — called by the issue sync and by
  `gauntlet sync` / `gauntlet link`
- `src/gauntlet/issues.py::block_content` and
  `src/gauntlet/issues.py::render_block` — the body of a new issue

## Depends on

- github — every read and write on GitHub
- state, layout — the feature's phase, artifacts and documents

## Layer

command (`docs/architecture.md`): may depend on command and base modules.

## Flows

- [Issue sync after a phase command](../cli/issue-sync.md) — passes
  through this module (reconcile)
