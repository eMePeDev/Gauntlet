# Progress: estimates

Handoff record for the `implement` phase. Read this before starting work
on `estimates`; update it after every implemented task (newest first).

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
