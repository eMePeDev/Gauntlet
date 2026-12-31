# Progress: gates-that-bite

Handoff record for the `implement` phase. Read this before starting work
on `gates-that-bite`; newest entry first.

## 2026-12-31 — task F done

**Done**
- `engine`, `init` and `issue-sync` closed with `gauntlet done`, on the
  user's request. Closing `init` closed issue #1.
- `themis.toml`: project name, `refined` instead of `clarified`, the
  unused `[mimir]` and `[hub]` tables removed, `[checks] tests` declared.
- Stale prose corrected in `themis/README.md` and four guardrails, in the
  scaffold and here.

**DoD shown**
- A search finds no document saying that no verdict engine exists, or that
  an evaluated kind has no automated check.
- In a clone with every feature `done`: a source change was refused at
  commit by `phase-order`, a failing test was refused by
  `gauntlet verdict --stage prepush`, and the unchanged tree passed it.
- The gate itself ran the suite here in each of the three `done`.

**Effect on tasks A–E, checked**
- A–E were exercised together in a temporary project with the real hooks,
  through two whole features; each gate blocked only its own case.
- With this feature the only one in `implement`, `phase-order` depends on
  it: once it is `done`, a source change needs a new feature.

**Broken, skipped or pending**
- The suite took up to two minutes through the gate on a loaded machine,
  against the 43 seconds planned for. Every push and `done` pays it.
- The recorded lead times of the three closed features (about 361 hours)
  include two weeks of waiting for `done`. They carry no tags, so no
  estimate uses them; their `estimate.md` says so.
- Stopping a timed-out check on Windows was not run.

**Current state**
- Every task is done. The feature is still in `implement`.

**Next**
- The user's: `gauntlet done gates-that-bite`, then the push.

## 2026-12-30 — task E done

**Done**
- Every approval records `approved_by` (git's `user.name`) and
  `approved_via` (`terminal` or `non-interactive`).
- `[approvals] require_terminal`, off by default: the four approving
  commands refuse without a terminal, before any write, and ask in one.

**DoD shown**
- Full suite: 488 tests in 38 files.
- With the installed CLI in a temporary project: refused through a pipe;
  in a real pseudo-terminal, `n` stopped it and `y` approved with
  `approved_via: terminal`.

**Effect on tasks A–D, checked**
- `refined` records its artifact before approving, so the terminal check
  runs at the start of the command, not at the approval.
- `reapprove` from task D is covered too, and replaces who approved; the
  first approver stays in the git history of the state file.

**Broken, skipped or pending**
- Nothing.

**Current state**
- Task F is open. It needs `engine`, `init` and `issue-sync` closed by
  the user.

**Next**
- Task F: turn it on in this repository.

## 2026-12-30 — task D done

**Done**
- `refined`, `planned` and `approve` record `approved_hash`, the document
  as it is on disk; for `tasks` it ignores which boxes are checked.
- Gate `approved-documents` and command `gauntlet reapprove`.
- `reapprove` sets `reapproved_at` and leaves `approved_at` alone.

**DoD shown**
- Full suite: 474 tests in 37 files.
- In a temporary project with the real hooks, a commit that changed an
  approved plan was blocked, then accepted after `gauntlet reapprove`; one
  that only checked a box was accepted.

**Effect on tasks A–C and on other flows, checked**
- Estimates measure phases with `approved_at`, which `reapprove` does not
  move.
- `phase-order` reads old state files with the same parser, so state
  written before these fields still loads.
- An existing test approved a task list that was not on disk. Approving a
  missing document is now refused, so that test writes the file.

**Broken, skipped or pending**
- This feature's own approvals predate the hash, so its documents are
  counted, not judged. The same holds for the other open features.

**Current state**
- Tasks E and F are open.

**Next**
- Task E: who approved, and how.

## 2026-12-30 — task C done

**Done**
- `phase-order` needs a feature in `implement` with `tasks` approved. On
  push, each non-merge commit that changes source is judged by the state
  file of that commit or its parent.
- One range helper for `changed_files`, `_diff` and the new commit list.
- `ProjectState.parse`, so an older version of the state can be read.

**DoD shown**
- Full suite: 462 tests in 36 files.
- The reproduction of 2026-12-26, in a throwaway clone with every feature
  `done`, now prints `[BLOCK] phase-order` and `Verdict: FAIL`.
- `gauntlet verdict --stage prepush` here judges the unpushed commits of
  this feature and passes.

**Effect on tasks A and B, checked**
- `gauntlet done` runs the verdict while the feature is still in
  `implement`, and the push afterwards judges each commit by its own
  state, so finishing and then pushing passes (tested).
- The project checks still run last and only in range mode.

**Broken, skipped or pending**
- `engine`, `init` and `issue-sync` still keep the gate open here until
  they are closed (task F).
- A merge commit's own conflict resolution is not judged.

**Current state**
- Tasks D–F are open.

**Next**
- Task D: approved documents.

## 2026-12-30 — task B done

**Done**
- New base module `checks.py` and the `project-checks` gate: commands
  under `[checks]` run on push and `done`, and block on their exit code.
- `[verdict] check_timeout_seconds`, default 600.
- `docs/architecture.md` and `GR-import-layers` list the new module.

**DoD shown**
- Full suite: 450 tests in 35 files. A first run failed two of the new
  tests for reasons in the tests themselves; that file was fixed and run
  again.
- In a temporary repository with a bare remote, a real `git push` was
  refused with a failing test and accepted once fixed, also from a git
  worktree, with a test that itself creates a repository.

**Effect on task A, checked**
- A failed check's message has several lines. `run_done` picked output
  lines starting with `[BLOCK]` and would have dropped the test output; it
  now reads whole results.
- `None` from task A is what "no checks declared" and "not run at
  `precommit`" return.

**Broken, skipped or pending**
- Deviation from the plan: a malformed `[checks]` fails the gate naming
  the key, instead of raising while the configuration loads, which would
  have broken phase commands that never use it.
- Setting `project-checks` to `off` still runs the commands, like every
  `off` gate; it only stops them from blocking.
- The Windows path (`taskkill`) is written but was not run.

**Current state**
- Tasks C–F are open. This repository declares no check yet (task F).

**Next**
- Task C: `phase-order` by commit.

## 2026-12-30 — task A done

**Done**
- A gate or evaluator may return `None`: nothing was checked. The report
  prints `[GUIDE]`, the JSON has `evaluated: false`, and it never blocks.
- `handoff_log_required` is evaluated: checking a task off without that
  feature's `progress.md` in the same change warns.
- ENGINE.md, the verdict map, two skills and the guardrail prose follow.

**DoD shown**
- Full suite: 423 tests. This repository's verdict prints 9 `[GUIDE]`.

**Broken, skipped or pending**
- The handoff check reads `tasks.md` only, not the `task-*.md` files of
  features split into modules.

**Current state**
- Tasks B–F are open. Nothing pushed.

**Next**
- Task B: the project's own checks.
