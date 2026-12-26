# Feature Specification: estimates

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

Give every feature a time estimate that comes from the project's own
history, record what it really took, and use the gap between the two to
make the next estimates better:

- at `specify`, the feature gets **tags** (area, kind of work, language,
  integration) and a **size**; the harness finds the most similar
  finished features by those tags and proposes a lead-time **range**
  from their actual times, corrected by the project's measured bias;
- at `tasks`, the estimate is refined with what the plan and task list
  now say;
- at `done`, the harness records the **actual** times itself (from
  timestamps it kept and from git), derives the real tags from the diff,
  and the agent writes the **key points** of the work — what weighed,
  what surprised, why the estimate missed;
- a report shows, feature after feature, whether the deviation between
  estimate and actual is shrinking.

### Why

The user wants the harness to estimate how long an activity will take,
and to get better at it over time. Today:

- `specs/<id>/cost.md` (the `spec-cost-tracking` skill) records only the
  minutes the agent's own clock saw, per phase: most rows read 0–6
  minutes. It misses the time a feature waits for the user's approvals
  and for the next task to start, which is most of the real time —
  `architecture-rules` took about 6 hours from spec to done while its
  `cost.md` adds up to about 8 minutes. Some rows have no start time;
  the token column has never been filled. An estimate trained on this
  would be wrong from the start.
- Nothing records when a phase happened: `core/state.json` keeps hashes
  and approvals, no timestamps.
- Past features cannot be found by similarity: there is no structured
  description of what kind of work each one was.

Measuring and calibrating are exact work and belong in the engine;
choosing tags, judging similarity and writing the key points are
judgment and belong in a skill. This feature ships both, plus the hooks
that run them at the right moments.

## User Scenarios

1. **Estimate at specify.** The agent writes a spec for `export-csv`.
   Following the `estimate` skill it runs `gauntlet estimate --tags`,
   picks `area: [cli, issues]`, `kind: [new-command]`,
   `language: [python]`, `integration: [gh]`, size `M`, writes them to
   `specs/export-csv/estimate.md`, then runs `gauntlet estimate
   export-csv`. The engine lists the three most similar finished
   features with their actual lead times, applies the calibration factor
   and writes `lead time 4h–7h (basis: issue-sync, flow-map,
   gh-paginate-comments; calibration ×1.3)` into the file. The agent
   reports it to the user with the basis.
2. **No history yet.** In a freshly initialised project the same command
   finds no finished feature and falls back to the size's default range
   from `themis.toml`, saying so (`basis: size M default, no history`).
3. **Refine at tasks.** After the task list is written, the agent
   updates the tags if the plan changed them and runs `gauntlet estimate
   export-csv` again; the estimate block for `tasks` is added next to
   the one for `specify`, which stays as it was.
4. **Actual at done.** The user runs `gauntlet done export-csv`. The
   engine writes the actual block: lead time from `started_at`
   to now, time in each phase, files and lines changed,
   languages and areas derived from the feature's commits, and the
   ratio to each estimate. It prints a reminder to write the key points.
   The agent, with the `estimate` skill, adds 3–5 key points and notes
   where predicted and derived tags differ ("expected only `cli`, also
   touched `scaffolding`").
5. **Is it learning?** `gauntlet estimate --report` lists every finished
   feature in order with its estimate range, actual, whether the actual
   fell inside the range and the actual/estimate ratio, then the median
   error and hit rate of the last five features against the five before.
6. **History from before this feature.** In this repository, `gauntlet
   estimate --backfill` fills the actual block of every feature already
   `done` from git (first commit of its spec, the commit that marked it
   done, the commits of its tasks), so the first real estimate already
   has a basis. The agent adds tags and key points to those files from
   each feature's `progress.md`.

## Functional Requirements

1. **Phase timestamps.** `core/state.json` gains, per artifact,
   `generated_at` (when the artifact was recorded) and `approved_at`
   (when it was approved), and, per feature, `started_at` (its first
   `specify`, never moved by a later one) and `done_at`; all UTC
   ISO-8601 (`2026-12-20T14:03:11Z`). They are written by the existing
   commands at the moment they record or approve (`specify`, `refine`,
   `refined`, `plan`, `planned`, `tasks`, `approve`, `implement`,
   `done`); re-recording an artifact updates `generated_at` and, since it
   drops the approval, its `approved_at` too. A `done` feature can be
   reopened (`implement`, or recording a document again): that clears
   `done_at`, which the next `done` writes anew. Older state
   files without them still load, and features without them are simply
   missing those times. ENGINE.md's schema documents the fields.
2. **`specs/<feature-id>/estimate.md`.** A file the agent and the engine
   share: YAML front matter, then `## Key points` in prose.

   ```yaml
   ---
   tags:
     area: [cli, issues]
     kind: [new-command]
     language: [python]
     integration: [gh]
   size: M
   estimates:
     specify:
       lead_time_hours: [4.0, 7.0]
       basis: [issue-sync, flow-map, gh-paginate-comments]
       calibration: 1.3
       at: 2026-12-20T14:05:00Z
     tasks: { ... same shape ... }
   actual:
     lead_time_hours: 6.2
     phase_hours: {specify: 0.4, planned: 1.1, tasks: 0.3, implement: 4.4}
     agent_minutes: 35        # from cost.md, when present
     files_changed: 14
     lines_changed: 1943
     languages: [python, markdown]
     areas: [cli, issues, scaffolding]
     ratio: {specify: 1.13, tasks: 1.02}
     source: state            # or git, when backfilled
     at: 2026-12-20T20:15:00Z
   ---
   ```

   The agent writes `tags` and `size`; the engine writes `estimates.*`
   and `actual`, and never touches `tags`, `size` or the prose. Tags are
   lowercase words joined by `-`. Tag dimensions are closed:
   `area`, `kind`, `language`, `integration`; sizes are `S M L XL`.
3. **`gauntlet estimate <feature-id>`.** Reads the feature's tags and
   size, scores every feature that has an `actual` block by weighted tag
   overlap (Jaccard per dimension, weights `area` 3, `kind` 2,
   `language` 1, `integration` 1), and takes the best five with a
   score above zero. With three or more, the range is the 25th–75th
   percentile of their actual lead times (min–max with fewer than four);
   otherwise the size's default range. The range is multiplied by the
   calibration factor (FR5). It writes the block for the feature's
   current phase (`specify` before `tasks` is generated, `tasks` after),
   replacing only that block, and prints the range, the basis with each
   feature's score and actual, and the factor. Missing tags or size →
   exit 1 naming what is missing.
4. **Actual at `done`.** After `done` succeeds, the engine writes the
   `actual` block: lead time from `started_at` to
   `done_at`; phase hours from consecutive timestamps; agent minutes as
   the sum of `cost.md` durations when that file exists; and, from git,
   files and lines changed, languages (by extension) and areas. The
   feature's commits are the commits that changed
   `specs/<feature-id>/tasks.md` — every task commit checks a box there
   — and their changes outside `specs/` and `core/state.json` are what is
   counted. A feature older than the timestamps gets the times it lacks
   from git, as in FR8, with `source: git`. Areas are
   the `toth/` modules whose flows cover the changed files, else the
   first two folders of each changed file's path. The ratio is actual
   over the midpoint of each estimate. A feature with no `estimate.md`
   gets one with only the `actual` block. Failing to write it never
   fails `done`: it warns and `gauntlet estimate --actual <feature-id>`
   writes it later.
5. **Calibration.** The factor is the median of actual/estimate-midpoint,
   the midpoint taken before that estimate's own calibration (otherwise a
   factor that works pulls the ratio to 1 and undoes itself),
   over the last ten finished features that have both (the `tasks`
   estimate when present, else `specify`), clamped to 0.5–3; with fewer
   than three such features it is 1.
6. **Defaults for the cold start.** `themis.toml` gains `[estimate]`
   with the size ranges in lead-time hours, written by `init` in the
   user-owned template and read with these defaults when absent:
   `S = [1, 4]`, `M = [4, 12]`, `L = [12, 36]`, `XL = [36, 96]`.
7. **`gauntlet estimate --tags`** lists every tag in use per dimension
   with how many features use it, so the agent reuses before inventing.
   **`--similar <feature-id>`** prints the ranked basis without writing.
   **`--report`** prints, per finished feature in `done_at` order: the
   estimate ranges, the actual, inside/outside, the ratio; then the
   median absolute percentage error and hit rate of the last five
   features against the five before, or "not enough history" with
   fewer than six.
8. **`gauntlet estimate --backfill`.** For each feature in phase `done`
   without an `actual` block, derive the times from git: start = the
   first commit that added `specs/<feature-id>/spec.md`, or the earliest
   start noted in its `cost.md` when that is before it, done = the
   commit that set the feature's phase to `done` in `core/state.json`,
   phase times from the commits that set each approval; the rest as in
   FR4; `source: git`. It never overwrites an existing `actual` block.
9. **`estimate` skill** (managed scaffold, the shared skill shape, no
   guardrail id). At specify: run `gauntlet estimate --tags`, choose
   tags reusing existing ones (a new tag is allowed and said to the
   user), choose the size from the spec's scope, run `gauntlet estimate
   <feature-id>`, report the range and its basis. At tasks: revise tags
   and size if the plan changed them, run it again. After `done`: write
   3–5 key points (what weighed, what surprised, why it missed) and
   compare predicted with derived tags. It never edits the engine's
   blocks by hand.
10. **Hooks.** The `gauntlet-specify` and `gauntlet-tasks` command
    wrappers tell the agent to follow the `estimate` skill after writing
    their artifact; `gauntlet done` prints a one-line reminder to write
    the key points.
11. **Guardrail.** A built-in, soft, guidance-only guardrail (paired yaml
    and prose): every feature has an estimate before its plan is
    approved and key points after `done`; scoped to `specify`, `tasks`
    and `implement`.
12. **`spec-cost-tracking`.** Stays, for agent minutes and tokens only;
    its text says that lead time and phase times now come from the
    engine.
13. **Dogfood.** This repository runs `--backfill` for its finished
    features, adds their tags and key points from their `progress.md`,
    and `estimates` itself is estimated with the new command.
14. **Tests.** Timestamps written and old state loading; estimate with
    no history (size default), with fewer than three similar features,
    with enough (percentiles); calibration median and clamp; actual
    block from a temp git repo (commits found through `tasks.md`, areas
    from a `toth/` flow and from paths); backfill from git history;
    `--tags`, `--similar`, `--report`; the engine never rewriting tags,
    size or prose; `done` succeeding when the estimate write fails.

## Out of Scope

- Estimating in story points or effort for people; the unit is the
  feature's lead time in hours, plus agent minutes as recorded.
- Excluding nights, weekends or the user's absences from lead time: it
  is calendar time.
- Measuring tokens (still best-effort in `cost.md`).
- Per-task estimates and actuals; the feature is the unit for now.
- Publishing estimates or key points to the GitHub issue: issue sync
  keeps mirroring the spec and the task list only.
- Machine learning or any model beyond the tag overlap, percentiles and
  median factor described above.

## Open Questions

- None. Decided with the user 2026-12-25, after mapping the phase flow
  (task A): lead time starts at `started_at`, so re-running `specify`
  does not reset it; `implement` may reopen a `done` feature, clearing
  `done_at`; re-running `refine` drops `approved_at` with the approval.
- None. Decided 2026-12-20, to confirm with the user before `refined`:
  lead time is calendar time from spec to done; the default size ranges
  are those in FR6; agent minutes keep coming from `cost.md`; a
  feature's commits are the ones that changed its `tasks.md`; the phase
  transition flow (`src/gauntlet/phases.py`, `state.py`) has no `toth/`
  map yet, so the plan starts with a task that maps it.
