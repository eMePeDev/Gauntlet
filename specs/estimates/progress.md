# Progress: estimates

Handoff record for the `implement` phase. Read this before starting work
on `estimates`; update it after every implemented task (newest first).

## 2026-12-25 — task H done: dogfood; all `estimates` tasks (A–H) complete

**Done**
- `gauntlet estimate --backfill` here: actuals for `agent-skills`,
  `plugins`, `architecture-rules`, `flow-map` and `gh-paginate-comments`.
  Tags, size and key points written from their `progress.md`, commits and
  measured times.
- `estimates` tagged and estimated at tasks: 7.6h–29.3h, resting on those
  five features, calibration 1.

**Broken, skipped or pending**
- That estimate will miss by a lot: the feature started on 2026-12-20 and
  is already past 120 hours of calendar time, most of it between sessions.
  It was also made during the last task, so it tests the command, not the
  method.
- What the history shows: in all five features, waiting for approvals and
  for the next step was most of the lead time, and the work itself about
  an hour or less. Tags and size say little about waiting, so expect wide
  ranges.
- `engine`, `init` and `issue-sync` have no `estimate.md`: they never
  reached `done`.
- Five features have an actual but no estimate (they predate the
  command), so calibration needs three, and the trend six, features
  estimated from now on.

**Current state**
- Every task is checked. Commits are local, not pushed.

**Next**
- The user: review, push (after `public-push-check`), `gauntlet done
  estimates`; then the key points of `estimates` itself.

## 2026-12-25 — task G done: skill, hooks and guardrail

**Done**
- `estimate` skill; `gauntlet-specify`/`gauntlet-tasks` wrappers point to
  it; soft guidance-only `GR-estimate-recorded` with its prose;
  `spec-cost-tracking` now says it measures the agent's time only. Copies
  refreshed here with `gauntlet init --no-deps`.
- A test parses the skill's own example with the engine, so the two
  cannot drift apart.

**Broken, skipped or pending**
- Nothing.

**Current state**
- New projects get the whole feature from `gauntlet init`.

**Next**
- Task H — dogfood on this repository.

## 2026-12-25 — task F done: `--report` and `--backfill`

**Done**
- `estimates.trend`/`accuracy`, `estimating.run_backfill`, both forms in
  the CLI. Shown on a clone of this repository: five features measured in
  about 3 seconds.

**Broken, skipped or pending**
- The clone showed that git alone misjudges a spec committed late:
  `plugins` read 8.7h instead of 31.6h. The start is now the earlier of
  the spec's commit and the first start in `cost.md` (spec FR8,
  ENGINE.md).
- `engine`, `init` and `issue-sync` are still in `implement` (never
  `done`), so backfill leaves them out.

**Current state**
- The engine part of the feature is complete.

**Next**
- Task G — skill, hooks and guardrail.

## 2026-12-25 — task E done: the actual, at `done`

**Done**
- `estimating.write_actual`: times, agent minutes, changes, ratios;
  called by `done` inside a guard, and by `--actual <feature-id>`.
- The gap task B left open: a time missing from `core/state.json` comes
  from git, with `source: git`. So `estimates` itself will get a real
  lead time at `done`, and task F's backfill only has to loop.

**Broken, skipped or pending**
- Adjusted in the spec: `core/state.json` is not counted as a changed
  file (the engine writes it), and an area without a `toth/` flow is the
  first two **folders** of the path; two segments would have made every
  file in `docs/` or `tests/` an area of its own.
- `done` leaves `estimate.md` uncommitted beside `core/state.json`: the
  commit that records `done` must include both.

**Current state**
- New features are measured from start to end.

**Next**
- Task F — `--report` and `--backfill`.

## 2026-12-25 — task D done: estimates from history

**Done**
- `estimates.py`: `similarity`, `most_similar`, `history_range`,
  `calibration`; `estimating.py`: history loading, `--tags`, `--similar`.

**Broken, skipped or pending**
- FR5 corrected in the spec: the ratio uses the estimate before its own
  calibration. Against the calibrated number, a factor that works would
  pull the median back to 1 and undo itself (there is a test for it).
- History is ordered by `actual.at`, so task E must write there the time
  the feature was done, not the time the block was written.
- Any shared tag gives a score above zero, so in a one-language project
  `language: [python]` alone makes features "similar". The weights keep
  them last; the printed scores show it.

**Current state**
- Works from hand-written `actual` blocks; nothing writes them yet.

**Next**
- Task E — actual at `done`.

## 2026-12-25 — task C done: `gauntlet estimate` with the cold start

**Done**
- `estimates.py` (base, pure): `estimate.md` parsing, tag/size checks,
  engine-block replacement, size ranges. `estimating.py` (command):
  `run_estimate`. `[estimate]` in config and in the user template.
- Better than planned: the engine edits the front matter by top-level
  key instead of re-emitting it, so the agent's tags keep even their
  comments and spacing.

**Broken, skipped or pending**
- Decided while writing, in ENGINE.md: `area` and `kind` are required,
  `language` and `integration` may be empty (a docs-only feature has
  neither); a `done` feature is refused, since estimating it with
  hindsight would spoil the history.
- A bad `[estimate]` table fails only `gauntlet estimate`, never the
  phase commands.

**Current state**
- Every estimate is the size default; history is task D.

**Next**
- Task D — estimates from history.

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
