# Tasks: estimates

Generated from `specs/estimates/plan.md`. Check off tasks as you
implement them — `gauntlet verdict` checks these boxes against your diff.

Each task is its own commit, run through the `task-loop` skill, and updates
`docs/ENGINE.md` for what it adds in that same commit. Managed scaffold
files are edited in `src/gauntlet/scaffold/` and refreshed here with
`gauntlet init --no-deps`. A commit that changes a file a `toth/` flow
covers updates that flow (at least its `verified_at`) in the same commit.

- [x] **A — Map the phase-transition flow.** `toth/cli/phase-transitions.md`
      from the code as it is: the `cli.py` phase commands (`specify`,
      `refine`, `refined`, `plan`, `planned`, `tasks`, `approve`,
      `implement`, `done`), `phases.py`'s `run_*`, `state.py`'s
      `record_artifact`/`approve`/`can_start`/`PHASE_ORDER`, with a Mermaid
      diagram, `covers`, `tests`, `verified_at`, and its unknowns listed;
      `gauntlet toth index` refreshes `toth/README.md`.
      **DoD:** `gauntlet toth find src/gauntlet/phases.py` lists the new
      flow; the verdict's `GR-toth-references` and `GR-toth-index` pass on
      the commit.
- [x] **B — Phase timestamps (FR1).** `state.utc_now()`;
      `ArtifactState.generated_at`/`approved_at` and
      `FeatureState.started_at`/`done_at`,
      optional and written only when set; `record_artifact`, `approve` and
      `run_done` set them;
      `started_at` only on the first `specify`; reopening a `done` feature
      clears `done_at`. ENGINE.md's `state.json` schema documents them;
      the phase-transitions map shows where they are written.
      **DoD:** tests: each command writes its field (clock replaced),
      re-recording updates `generated_at`
      and drops `approved_at`, a second `specify` keeps `started_at`,
      reopening clears `done_at`, an old `state.json` without the
      fields loads and saves byte-identical. Shown in a temp project
      (`gauntlet init`): `specify` → `refined` → `planned` leaves the three
      timestamps in `core/state.json`.
- [x] **C — `gauntlet estimate <feature-id>` with the cold start
      (FR2, FR3 default path, FR6).** New base `estimates.py`: parse and
      write `estimate.md` (tags/size validated, engine blocks replaced,
      tags/size/prose kept), size default range. New command
      `estimating.py`: current phase (`specify` before `tasks.md` is
      recorded, else `tasks`), writes that block with `basis: size <S>
      default, no history`, calibration 1. `[estimate]` in `config.py`
      (FR6 defaults when absent) and in the user `themis.toml` template.
      `cli.py`: the `estimate` command, exit 1 naming missing tags/size.
      Both modules added to `docs/architecture.md` and
      `GR-import-layers.yaml`; `toth/cli/estimate.md` mapped; ENGINE.md:
      `estimate.md`, the command, `[estimate]`.
      **DoD:** tests for parse/validate/write (engine write keeps tags,
      size and prose byte for byte), defaults, missing tags → exit 1, the
      `specify` vs `tasks` block. Shown in a temp project: an
      `estimate.md` with tags and size `M` gets `lead_time_hours: [4, 12]`;
      run again after `tasks`, the `specify` block is unchanged and a
      `tasks` block is added.
- [x] **D — Estimates from history (FR3, FR5, FR7 `--tags`/`--similar`).**
      In `estimates.py`: weighted Jaccard (3/2/1/1), top-5 basis with
      score > 0, range (p25–p75 with ≥4, min–max with 3, default below 3),
      calibration (median of the last 10 ratios, tasks else specify,
      clamped 0.5–3, 1 below 3). `estimating.py` loads every feature's
      `estimate.md` in `done_at` order. `--tags` and `--similar` in
      `cli.py`; printed basis shows each feature's score and actual.
      ENGINE.md updated.
      **DoD:** unit tests for similarity, each range branch, calibration
      median and both clamps; `--tags` counts; `--similar` writes nothing.
      Shown in a temp project with four hand-written finished
      `estimate.md` files: the estimate uses their percentiles and factor,
      and the basis is printed.
- [ ] **E — Actual at `done` (FR4, FR10 reminder).** `estimating.py`:
      lead time and phase hours from state timestamps, agent minutes from
      `cost.md`, feature commits = commits that changed
      `specs/<id>/tasks.md`, their `--numstat` outside `specs/` →
      files/lines, languages by extension, areas from `toth` modules else
      the first two path segments, ratio to each estimate midpoint,
      `source: state`. `done` in `cli.py` writes it after `run_done`
      succeeds, inside a guard that only warns, then prints the
      key-points reminder; `--actual <id>` writes it later. ENGINE.md and
      the phase-transitions map updated.
      **DoD:** temp-git-repo tests: commits found through `tasks.md`,
      areas from a `toth/` flow and from paths, a feature without
      `estimate.md` gets one with only `actual`, a forced write failure
      leaves `done` at exit 0 with a warning. Shown end to end in a temp
      project: `specify` … `done` writes the actual block.
- [ ] **F — `--report` and `--backfill` (FR7, FR8).** Report: per finished
      feature in `done_at` order, ranges, actual, inside/outside, ratio;
      then median absolute percentage error and hit rate, last 5 vs the
      previous 5, or "not enough history" below 6. Backfill: for each
      `done` feature without `actual`, start = commit adding `spec.md`,
      approvals and done from the `core/state.json` versions in `git log`,
      the rest as in E, `source: git`; never overwrites. ENGINE.md updated.
      **DoD:** tests for the report statistics and the fewer-than-6 case;
      backfill on a temp repo whose history has two features (one commit
      touching both) gives each its own times and leaves an existing
      `actual` untouched. Shown: `gauntlet estimate --backfill` then
      `--report` on a clone of this repository.
- [ ] **G — Skill, hooks, guardrail (FR9–FR12).** Managed scaffold: the
      `estimate` skill; `gauntlet-specify` and `gauntlet-tasks` wrappers
      pointing to it; built-in soft guidance-only `GR-estimate-recorded`
      (yaml + prose, scoped to specify/tasks/implement);
      `spec-cost-tracking` text saying lead time and phase times now come
      from the engine. Copies refreshed with `gauntlet init --no-deps`;
      scaffolding tests' skill lists updated. ENGINE.md's scaffold list.
      **DoD:** suite passes, drift test included; `gauntlet init` in a
      temp project installs the skill, the guardrail pair and the new
      wrapper text; the verdict lists `GR-estimate-recorded` as guidance.
- [ ] **H — Dogfood (FR13).** In this repository: `gauntlet estimate
      --backfill`; tags, size and 3–5 key points for every finished
      feature from its `progress.md` (using `--tags` to reuse words);
      `estimates` itself tagged and estimated with `gauntlet estimate
      estimates`.
      **DoD:** every `done` feature has an `estimate.md` with tags, size,
      key points and `actual`; `gauntlet estimate --report` lists them;
      `estimates` has a `specify`/`tasks` estimate with a printed basis.
