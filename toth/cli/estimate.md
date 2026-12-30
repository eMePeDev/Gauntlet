---
module: cli
flow: estimate
covers:
  - "src/gauntlet/cli.py"
  - "src/gauntlet/estimating.py"
  - "src/gauntlet/estimates.py"
verified_at: 9dc419ac835bda3710070b1d1c3ec139a2e98477
tests:
  - "tests/test_estimates.py"
  - "tests/test_estimating.py"
  - "tests/test_actual.py"
---
# Flow: Time estimate of a feature

## Purpose

Give a feature a lead-time range from the tags and size the agent wrote,
and keep it in `specs/<feature-id>/estimate.md` next to them.

## Entry point

`gauntlet estimate <feature-id>` — `src/gauntlet/cli.py::estimate`; and,
for what the feature took, the end of `gauntlet done`
(`src/gauntlet/cli.py::_record_actual_quietly`) or `--actual`.

## Steps

1. Load the feature; unknown or `done` is refused —
   `src/gauntlet/estimating.py::run_estimate`.
2. Read `estimate.md` and check its tags and size, refusing with every
   problem named — `src/gauntlet/estimates.py::parse`,
   `src/gauntlet/estimates.py::problems`.
3. Load the history (every other feature with an actual lead time, in the
   order they were done), rank it by tag overlap, and take the range of
   the best five; with fewer than three, the size's range from
   `[estimate]`, else the built-in one. Multiply by the calibration —
   `src/gauntlet/estimating.py::load_history`,
   `src/gauntlet/estimates.py::most_similar`,
   `src/gauntlet/estimates.py::history_range`,
   `src/gauntlet/estimates.py::size_range`,
   `src/gauntlet/estimates.py::calibration`.
4. Choose the block: `tasks` once a `tasks` artifact is recorded, else
   `specify`.
5. Rewrite only the `estimates` key of the front matter —
   `src/gauntlet/estimates.py::replace_blocks`.
6. Print the range, basis (each feature's score and actual) and
   calibration — `src/gauntlet/cli.py::_print_estimate`.

`--similar` runs steps 2 and 3's ranking only
(`src/gauntlet/estimating.py::run_similar`); `--tags` counts the tags of
every `estimate.md` (`src/gauntlet/estimating.py::run_tags`). Neither
writes.

The actual, at `done` — `src/gauntlet/estimating.py::write_actual`:

1. Take the feature's times from state, and those missing from git —
   `src/gauntlet/estimating.py::_feature_times`,
   `src/gauntlet/estimating.py::_git_times`. No start or end: refused.
2. Hours per phase and in total, and the agent's minutes from `cost.md` —
   `src/gauntlet/estimating.py::_phase_hours`,
   `src/gauntlet/estimating.py::_agent_minutes`.
3. Files, lines, languages and areas of the commits that changed
   `tasks.md` — `src/gauntlet/estimating.py::_changes`,
   `src/gauntlet/toth.py::flows_covering`.
4. The ratio to each estimate, then rewrite only the `actual` key —
   `src/gauntlet/estimates.py::ratios`,
   `src/gauntlet/estimates.py::replace_blocks`.

`--backfill` does this for every `done` feature without an `actual`
(`src/gauntlet/estimating.py::run_backfill`). `--report` only reads the
history and prints it with the trend —
`src/gauntlet/cli.py::_print_report`, `src/gauntlet/estimates.py::trend`.

## Diagram

```mermaid
sequenceDiagram
    actor Agent
    participant Cli as cli.estimate
    participant Est as estimating
    participant Pure as estimates (pure)
    participant File as estimate.md
    Agent->>File: tags, size
    Agent->>Cli: gauntlet estimate <feature-id>
    Cli->>Est: run_estimate
    Est->>File: read
    Est->>Pure: parse, problems
    Est->>File: read every other feature's
    Est->>Pure: most_similar, history_range or size_range, calibration
    Est->>Pure: replace_blocks(estimates)
    Est->>File: write
    Est-->>Cli: range, basis, calibration
    Agent->>Cli: gauntlet done <feature-id>
    Cli->>Est: write_actual
    Est->>Est: times (state, git), cost.md, commits of tasks.md
    Est->>File: write actual
```

## State and data

| Reads / writes | What | Where |
|---|---|---|
| reads | the feature's phase and whether `tasks` is recorded | `core/state.json` |
| reads | size ranges | `themis.toml` `[estimate]` |
| reads | `tags`, `size` | `specs/<feature-id>/estimate.md` |
| reads | the others' `tags`, `estimates`, `actual` | `specs/*/estimate.md` |
| writes | `estimates.specify` or `estimates.tasks` | `specs/<feature-id>/estimate.md` |
| reads | the feature's timestamps and approvals, also in past commits | `core/state.json` |
| reads | rows' times | `specs/<feature-id>/cost.md` |
| reads | flows' `covers`, for the areas | `toth/` |
| writes | `actual` | `specs/<feature-id>/estimate.md` |

## Side effects

| Category | Effect | Reversible |
|---|---|---|
| filesystem | rewrites the engine's block of `estimate.md`, creating the file at `done` when missing | from git; running it again replaces the same block |

## Invariants

- The agent's part (tags, size, prose, comments beside them) is kept
  byte for byte; the engine never writes it.
- A refused command writes nothing.
- A `done` feature is never estimated: hindsight would spoil the history.
- `--backfill` never replaces an `actual` block; `--actual` and `done` do.
- Failing to record the actual never changes `done`'s exit code.

## Pitfalls

- Calibration compares with the estimate before its own factor; comparing
  with the calibrated one would make a working factor drift back to 1.
- YAML reads an unquoted timestamp as a date; `src/gauntlet/estimates.py::_plain`
  turns it back into the string form, so blocks round-trip.
- Comments **inside** an engine block are lost when it is rewritten.

- Work committed without checking a box in `tasks.md` is not counted in
  files, lines, languages and areas; lead time does not depend on it.
- `done` leaves `estimate.md` changed in the working tree, like
  `core/state.json`: both go in the commit that records `done`.

- A spec committed late would shorten the lead time read from git
  (`plugins` here: 8.7h by commits, 31.6h really), so the earliest start in
  `cost.md` wins when it is before the commit.

## Unknowns

- Author dates are used for times from git; on a history whose dates were
  rewritten they may be wrong. `source: git` marks them.
