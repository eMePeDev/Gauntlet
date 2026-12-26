# Implementation Plan: estimates

**Depends on:** `specs/estimates/spec.md` (must be refined and approved)

## Approach

The work splits along the line the spec draws: exact measurement in the
engine, judgment in a skill.

1. **Map first.** The phase-transition flow (`specify` … `done`: the
   `cli.py` commands, `phases.py`'s `run_*`, `state.py`'s
   `record_artifact`/`approve`/`can_start`) has no `toth/` document. The
   first task maps it as `toth/cli/phase-transitions.md`, so the
   timestamp changes are made against a map, per the `toth` skill.
2. **Timestamps in state (FR1).** `ArtifactState` gains `generated_at`
   and `approved_at`, `FeatureState` gains `started_at` and `done_at`, all optional
   strings, written only when set (an old `state.json` loads and saves
   unchanged until a command touches that feature). One clock function
   in `state.py` (`utc_now()`, ISO-8601 with `Z`, seconds precision)
   that tests replace. `record_artifact` sets `generated_at`, `approve`
   sets `approved_at`, `run_done` sets `done_at`; a new feature gets
   `started_at`, and leaving `done` clears `done_at`.
3. **The estimate file and the arithmetic, pure (FR2, FR3, FR5).** A new
   base module `estimates.py` owns `specs/<id>/estimate.md`: parse it
   (reusing `toth.parse_front_matter`), validate tags (closed dimensions,
   lowercase-hyphen words) and size, and write it back with only
   `estimates.<phase>` or `actual` replaced — the front matter is
   re-emitted from the parsed mapping with `tags` and `size` copied
   verbatim, and the prose after the front matter is kept byte for byte.
   It also holds the pure functions: weighted Jaccard similarity
   (`area` 3, `kind` 2, `language` 1, `integration` 1), the ranked basis
   (top 5, score > 0), the range (p25–p75 with ≥4, min–max with 3, size
   default below 3), the calibration factor (median ratio of the last
   10, clamped 0.5–3, 1 below 3 features) and the report statistics
   (median absolute percentage error, hit rate, last 5 vs previous 5).
   No git, no state, no clock inside: everything is passed in, so each
   rule is a unit test.
4. **The behaviour (FR3–FR8).** A new command module `estimating.py`
   gathers what the pure functions need: every feature's `estimate.md`
   and `done_at` order, the size defaults from config, the feature's
   current phase (`specify` block before `tasks.md` is recorded, `tasks`
   after). For the actual block it reads timestamps from state, sums
   `cost.md` durations, and asks git (through `gates._run_git`) for the
   commits that changed `specs/<id>/tasks.md`, then their `--numstat`
   outside `specs/`; languages come from file extensions, areas from
   `toth.flows_covering` (module of each covering flow) else the first
   two path segments. Backfill walks `git log` of `core/state.json`,
   reading each version with `git show`, to find the first commit where
   each artifact was approved and the feature reached `done`; start is
   the commit that added `spec.md`.
5. **CLI (FR3, FR4, FR7, FR8, FR10).** One `gauntlet estimate` command
   in `cli.py`: `<feature-id>` writes the current phase's block;
   `--tags`, `--similar <id>`, `--report`, `--backfill`,
   `--actual <id>` are mutually exclusive modes. `done` calls the actual
   writer after `run_done` succeeds, inside a guard that turns any error
   into a warning (exit stays 0), then prints the key-points reminder.
6. **Config (FR6).** `GauntletConfig` gains `estimate_sizes:
   dict[str, list[float]]` read from `[estimate]`, defaulting to the
   FR6 ranges when absent; `save` writes it back only when present in the
   file, so existing `themis.toml` files stay as they are. The user-owned
   `themis.toml` template gains the `[estimate]` table for new projects.
7. **Scaffold (FR9–FR12).** Managed: the `estimate` skill, the
   `gauntlet-specify`/`gauntlet-tasks` wrappers pointing to it, the soft
   guidance-only guardrail `GR-estimate-recorded` (yaml + prose), and the
   `spec-cost-tracking` skill text. Edited in `src/gauntlet/scaffold/`,
   refreshed here with `gauntlet init --no-deps`.
8. **Contract and dogfood (FR1, FR13).** ENGINE.md documents the state
   fields, `estimate.md`, the `estimate` command, `[estimate]` and the
   `done` addition in the same commits as the behaviour. Last, this
   repository backfills its finished features, writes their tags and
   key points from `progress.md`, and estimates `estimates` itself.

## Architecture fit

- `estimates.py` → **base**: an on-disk format plus pure functions with
  no project knowledge beyond the file's shape. It may import
  `toth` (base, for `parse_front_matter`) and `layout`; nothing else.
- `estimating.py` → **command**: the behaviour of `gauntlet estimate`
  and of the `done` addition. It imports base (`state`, `config`,
  `layout`, `toth`, `estimates`) and command (`gates._run_git`, already
  "the git runner" per `docs/architecture.md`).
- `state.py`, `config.py` stay base; `phases.py` stays command; the new
  subcommand's parsing and output go in `cli.py`.
- Both new modules are added to `docs/architecture.md`'s layer table and
  to `themis/rules/GR-import-layers.yaml` in the task that creates them,
  so the hard `import_boundaries` gate checks them from their first line.
  No exception is needed.
- No new dependency: YAML via the `pyyaml` already used by `rules.py`.

## Flows affected

- `toth/cli/issue-sync.md` — read. It covers `cli.py`, `config.py` and
  `state.py`, which this feature changes; its behaviour does not change
  (issue sync mirrors spec and tasks only), so each commit touching
  those files refreshes its `verified_at` after re-checking it
  (`GR-toth-freshness`).
- Phase transitions (`cli.py` phase commands, `phases.py`, `state.py`) —
  **not mapped yet**. Task A maps it as `toth/cli/phase-transitions.md`
  before any task changes it; later tasks update that map with the
  timestamp writes and the `done` addition.
- `gauntlet estimate` — new flow; mapped as `toth/cli/estimate.md` in
  the task that adds the command.

## Affected areas

- `src/gauntlet/state.py` — timestamps, `utc_now()`.
- `src/gauntlet/phases.py` — `run_done` sets `done_at`.
- `src/gauntlet/config.py` — `[estimate]` sizes.
- `src/gauntlet/estimates.py` (new, base) — `estimate.md` format and the
  arithmetic.
- `src/gauntlet/estimating.py` (new, command) — gathering, git, writes.
- `src/gauntlet/cli.py` — `estimate` command; `done` writes the actual
  block and prints the reminder.
- `src/gauntlet/scaffold/user/themis.toml` — `[estimate]`.
- `src/gauntlet/scaffold/managed/dot-claude/skills/estimate/SKILL.md`
  (new), `.../commands/gauntlet-specify.md`, `.../gauntlet-tasks.md`,
  `.../skills/spec-cost-tracking/SKILL.md`,
  `.../themis/rules/builtin/GR-estimate-recorded.yaml` plus its prose,
  and their refreshed copies in this repo.
- `docs/ENGINE.md`, `docs/architecture.md`,
  `themis/rules/GR-import-layers.yaml`.
- `toth/cli/phase-transitions.md`, `toth/cli/estimate.md` (new),
  `toth/cli/issue-sync.md` (`verified_at`).
- Tests: new `tests/test_estimates.py` (pure), `tests/test_estimating.py`
  (temp git repos), additions to state, config, done and scaffolding
  tests (`SKILLS`/`USER_INVOCABLE` lists, drift).
- Dogfood: `specs/<id>/estimate.md` for every finished feature here and
  for `estimates`.

## Risks

- **Rewriting the front matter loses the agent's YAML comments and key
  order.** Mitigation: tags and size are copied as parsed values, the
  prose is kept byte for byte, and a test checks both survive an engine
  write; comments inside the front matter are documented as not kept.
- **Feature commits found through `tasks.md` miss work.** A commit that
  forgot to check its box, or the plan/spec commits, are not counted;
  a project that does not follow one-commit-per-task gets low numbers.
  Mitigation: the actual block's size figures are secondary to lead
  time (which comes from timestamps); ENGINE.md states the rule.
- **Backfill on a history with parallel sessions.** `core/state.json`
  holds every feature, so a commit can change several; the walk reads
  only the feature's own entry per version. Rebases or squashed history
  can move times; `source: git` marks these blocks as approximate.
- **Small history makes percentiles noisy.** Below three similar
  features the size default is used; the basis is always printed so the
  user sees what the number rests on.
- **Calendar lead time includes nights and waiting.** Accepted in the
  spec; the report makes the spread visible instead of hiding it.
- **`done` must not break.** The actual write runs after the phase is
  saved, inside a guard; a test forces it to fail and checks `done`
  still exits 0 with a warning.
- **Parallel sessions in this folder.** Commits stage only this
  feature's files and check that the `core/state.json` diff contains
  only `estimates`.
