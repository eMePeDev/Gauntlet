---
module: cli
flow: estimate
covers:
  - "src/gauntlet/cli.py"
  - "src/gauntlet/estimating.py"
  - "src/gauntlet/estimates.py"
verified_at: 4be157e1bf821854a90b05cf5fe5c4a7ce1d12f4
tests:
  - "tests/test_estimates.py"
  - "tests/test_estimating.py"
---
# Flow: Time estimate of a feature

## Purpose

Give a feature a lead-time range from the tags and size the agent wrote,
and keep it in `specs/<feature-id>/estimate.md` next to them.

## Entry point

`gauntlet estimate <feature-id>` — `src/gauntlet/cli.py::estimate`.

## Steps

1. Load the feature; unknown or `done` is refused —
   `src/gauntlet/estimating.py::run_estimate`.
2. Read `estimate.md` and check its tags and size, refusing with every
   problem named — `src/gauntlet/estimates.py::parse`,
   `src/gauntlet/estimates.py::problems`.
3. Take the size's range from `[estimate]`, else the built-in one —
   `src/gauntlet/estimates.py::size_range`.
4. Choose the block: `tasks` once a `tasks` artifact is recorded, else
   `specify`.
5. Rewrite only the `estimates` key of the front matter —
   `src/gauntlet/estimates.py::replace_blocks`.
6. Print the range, basis and calibration —
   `src/gauntlet/cli.py::_print_estimate`.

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
    Est->>Pure: parse, problems, size_range
    Est->>Pure: replace_blocks(estimates)
    Est->>File: write
    Est-->>Cli: range, basis, calibration
```

## State and data

| Reads / writes | What | Where |
|---|---|---|
| reads | the feature's phase and whether `tasks` is recorded | `core/state.json` |
| reads | size ranges | `themis.toml` `[estimate]` |
| reads | `tags`, `size` | `specs/<feature-id>/estimate.md` |
| writes | `estimates.specify` or `estimates.tasks` | `specs/<feature-id>/estimate.md` |

## Side effects

| Category | Effect | Reversible |
|---|---|---|
| filesystem | rewrites the engine's block of `estimate.md` | from git; running it again replaces the same block |

## Invariants

- The agent's part (tags, size, prose, comments beside them) is kept
  byte for byte; the engine never writes it.
- A refused command writes nothing.
- A `done` feature is never estimated: hindsight would spoil the history.

## Pitfalls

- YAML reads an unquoted timestamp as a date; `src/gauntlet/estimates.py::_plain`
  turns it back into the string form, so blocks round-trip.
- Comments **inside** an engine block are lost when it is rewritten.

## Unknowns

- None.
