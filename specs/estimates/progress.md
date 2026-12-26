# Progress: estimates

Handoff record for the `implement` phase. Read this before starting work
on `estimates`; update it after every implemented task (newest first).

## 2026-12-25 — task B done: phase timestamps

**Done**
- `core/state.json`: `generated_at`/`approved_at` per artifact,
  `started_at`/`done_at` per feature, all from `state.utc_now()` and
  written only when set. Tests in `tests/test_timestamps.py`; ENGINE.md
  and the phase-transitions map updated.
- The three questions task A raised were decided by the user and are in
  the spec: `started_at` is set once and survives a second `specify`;
  `implement` may reopen a `done` feature, clearing `done_at`; a dropped
  approval drops its time.

**Broken, skipped or pending**
- `estimates` itself entered the state before this task, so it has no
  `started_at`, and backfill (FR8) covers only features already `done`.
  Task E must decide what `done` does for a feature with no
  `started_at`: reading the start from git, as backfill does, is the
  natural fallback.
- Tests that patch the clock must patch both `gauntlet.state.utc_now` and
  `gauntlet.phases.utc_now` (`phases` imports the name).

**Current state**
- Every phase command run from now on records its times, in this
  repository too (the CLI is installed editable).

**Next**
- Task C — `gauntlet estimate <feature-id>` with the cold start.

## 2026-12-25 — task A done: phase-transition flow mapped

**Done**
- `toth/cli/phase-transitions.md`: `specify` to `done` as the code does
  it today, linked from `toth/cli/README.md` and the index. Re-runs were
  observed in a throwaway project, not only read.
- `cost.md`: the plan and tasks rows had durations that did not match
  their own timestamps (4m and 3m); corrected to 2m and 1m.

**Broken, skipped or pending**
- No code changed. Three behaviours the map shows matter to task B, for
  the user to decide before it starts:
  - `implement` on a `done` feature moves it back to `implement`, though
    ENGINE.md calls `done` terminal. Does it reopen (and clear
    `done_at`), or should it be refused?
  - re-running `specify` replaces the artifact, so by FR1 it resets
    `generated_at`, which is the start of the lead time (FR4).
  - re-running `refine` replaces the `refined` artifact, which would drop
    its `approved_at` along with the approval.
- `[phases] require_approval` in `themis.toml` is read by nothing
  (noted in the map, out of this feature's scope).

**Current state**
- The flow is mapped, so tasks B and E can change it; both update the map
  in their own commit.

**Next**
- Task B — phase timestamps.
