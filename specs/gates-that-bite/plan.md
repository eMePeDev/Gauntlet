# Implementation Plan: gates-that-bite

**Depends on:** `specs/gates-that-bite/spec.md` (must be refined and approved)

## Approach

### 1. A third outcome: not checked

A gate or evaluator returns `(passed, message)` today. `passed` becomes
`bool | None`, where `None` means nothing was checked. `run_verdict`
turns `None` into `passed=True, evaluated=False` on `GateResult`, which
gains `evaluated: bool = True`. `evaluate_rule` returns `None` for a kind
with no evaluator. `format_human` prints `[GUIDE]` for an unevaluated
result, `format_json` adds the `evaluated` key, and blocking does not
change. No gate signature changes.

### 2. Project checks

- **Config** (`config.py`): `[checks]`, a table of name to command;
  `[verdict] check_timeout_seconds`, default 600. An invalid value raises
  `ValueError` naming the key, as `[claude] plugins` does. `save` writes
  each table only when it is set, so existing files round-trip unchanged.
- **Runner** (new base module `checks.py`):
  `run_check(name, command, cwd, timeout) -> CheckResult` with the exit
  code, whether it timed out, and the last 20 lines of combined output.
  - The command runs through the shell, since the user writes a command
    line. This is the trust level of a Makefile: whoever can edit
    `themis.toml` can already edit the hooks' project.
  - It runs in its own process group, and a timeout ends the whole
    group, not only the shell.
  - Git's repository variables (`GIT_DIR`, `GIT_INDEX_FILE` and the
    others `git rev-parse --local-env-vars` lists) are removed from its
    environment. A push from a git worktree exports `GIT_DIR` to the hook
    (confirmed on 2026-12-29), and a test suite that creates temporary
    repositories would then act on the real one.
- **Gate** `gate_project_checks` in `gates.py`: returns `None` with no
  `[checks]`, and `None` in `staged` mode with a message saying they run
  at push and `done`. Otherwise it runs every check in file order, one at
  a time, and reports all failures together.
- **Recursion:** a check that calls the verdict of the same project would
  loop. The runner sets `GAUNTLET_CHECKS_ROOT`; the gate **fails** when it
  finds its own root there, so the variable cannot be used to skip checks.

`plugins.Env.run` is not reused: it takes an argument list, does not end
a process group and leaves the environment alone.

### 3. `phase-order` by commit

- One helper picks the range that `changed_files` and `_diff` each work
  out today, so the three cannot disagree.
- `staged`: a source change needs a feature with `phase == "implement"`
  and `tasks` approved in the working tree's state.
- `range`: list the non-merge commits of the range. For each that changes
  source, read `core/state.json` at the commit and at its first parent
  (`git show <sha>:./core/state.json`). The commit is covered when either
  one has a feature in `implement` with `tasks` approved, or when a
  feature reached `done` in that commit. The last case covers a local
  squash of a whole feature.
- A commit with no state in itself or its parent is skipped (FR9). An
  unreadable state counts as not covering.
- The failure lists each offending commit as `<short sha> <subject>`.

### 4. Approved documents

- `state.py`: `DOCUMENT_OF_PHASE` maps `refined`, `planned` and `tasks` to
  `spec.md`, `plan.md` and `tasks.md`. `approval_hash(phase, content)`
  hashes the text, with every `- [x]` read as `- [ ]` for `tasks`.
- `ArtifactState` gains optional `approved_hash`, `approved_by`,
  `approved_via` and `reapproved_at`, written only when set. The existing
  `hash` keeps its meaning. A missing `approved_hash` marks an approval
  made before this feature.
- `phases.py`: `run_approve(root, feature_id, phase, via)` reads the
  document, refuses a missing one, and records the approval. `refined`,
  `planned` and `approve` call it. It loads and saves its own state before
  the next phase runs, which keeps clear of the stale-state trap recorded
  in `toth/cli/phase-transitions.md`.
- `run_reapprove` requires an existing approval and no clarification
  marker. It updates the hash and who approved, and sets `reapproved_at`.
  `approved_at` stays, because `estimating.py` measures phases with it.
- `gate_approved_documents` compares each approved document of every
  feature that is not `done`. A deleted document is a difference.

### 5. Who approved, and how

- `approved_by` is `git config user.name`, left out when unset.
  `approved_via` is `terminal` when stdin and stdout are terminals.
- `[approvals] require_terminal`: when true, `refined`, `planned`,
  `approve` and `reapprove` exit 1 without a terminal, before writing
  anything, and ask for confirmation in one. `cli.py` holds this check.

### 6. Session handoff evaluator

`handoff_log_required`: for each feature whose `tasks.md` gains a line
with a checked box, its `progress.md` must be among the changed paths. It
reads `added_lines`, like `import_boundaries`.

### 7. Documentation and cleanup

- Each task updates `docs/ENGINE.md` and the flow maps with its behaviour.
- `verdict-triage`, `add-guardrail`, `task-loop` and the
  `gauntlet-implement` command are edited in the scaffold and refreshed
  with `gauntlet init`. The stale guardrail prose is corrected both in
  the scaffold and in this repository.
- `themis.toml` here: name, `refined`, no `[mimir]` or `[hub]`, and
  `[checks] tests`.

## Architecture fit

- New base module `src/gauntlet/checks.py`: runs one command and knows
  nothing about the project. It is added to the layer table in
  `docs/architecture.md` and to `GR-import-layers` in the same commit.
  **Approving this plan approves that change to the architecture.**
- `gates.py`, `verdict.py` and `phases.py` stay command, `state.py` and
  `config.py` stay base, `cli.py` stays cli. `gates.py` gains imports of
  `checks` and `config`, both base.
- No third-party dependency and no exception.

## Flows affected

- `toth/cli/verdict.md`: read and changed. Four of its Pitfalls are fixed
  here.
- `toth/cli/phase-transitions.md`: read and changed (approval steps,
  `reapprove`, the skeleton-hash pitfall).
- `toth/cli/issue-sync.md`: read; changed only by adding `reapprove` as a
  caller and refreshing `verified_at`, since it covers the same files.
- `toth/cli/estimate.md`: covers how times are read. It must be read
  before the approval task; `approved_at` keeps its meaning.
- Not mapped yet: `gauntlet init`, which this feature changes only
  through the template files it copies, not its code.

## Affected areas

- New: `src/gauntlet/checks.py`, `tests/test_checks.py`,
  `tests/test_approved_documents.py`, `tests/test_phase_order_range.py`.
- Changed: `gates.py`, `verdict.py`, `state.py`, `config.py`, `phases.py`,
  `cli.py` in `src/gauntlet/`, and their existing tests.
- Scaffold: `user/themis.toml`, guardrail prose, `themis/README.md`, three
  skills and one command.
- `docs/ENGINE.md`, `docs/architecture.md`, `themis.toml`,
  `themis/rules/GR-import-layers.yaml`, `toth/cli/`.

## Risks

- **Pushing and `done` take longer.** This repository's suite adds about
  43 seconds to each. Accepted in the spec; `precommit` stays fast.
- **The checks judge the working tree, not the pushed commits.** With
  uncommitted changes, a push can pass or fail for code it does not
  contain. The report names this when the tree is dirty; testing the exact
  commits is a job for CI.
- **History rewritten before a push** can produce a commit whose state
  shows no active feature. The squash case is covered; for others the
  message names the commit, and `[gates]` can relax the gate for one push.
- **The new gates block their own development.** `approved-documents`
  sees only approvals with the new hash, and this feature's approvals
  predate it, so it cannot lock itself out.
- **A stale open feature keeps `phase-order` open.** `engine`, `init` and
  `issue-sync` are such features here. The last task needs the user to
  have closed them, and shows the gate refusing with none active.
- **Side effects of closing them:** `gauntlet done` closes public issue
  `init` (#1) and records an actual time that spans weeks. Whether those
  times should feed later estimates is for the user to see at that point.
- **Windows:** ending a process group works differently there. The code
  takes the platform's path, but only macOS is exercised here.
- **Unknown still open:** whether anything outside this repository parses
  `[PASS]` lines or the JSON. The JSON only gains a key; the text changes
  `PASS` to `GUIDE` for rules nothing checks.
