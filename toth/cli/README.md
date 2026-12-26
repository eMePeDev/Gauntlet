# Module: cli

## Responsibility

`src/gauntlet/cli.py`: the `gauntlet` command line. It parses arguments,
calls the command modules, prints their results and sets exit codes, and
wires the steps every phase command shares (the repository up-to-date
check, the issue sync). It holds no lifecycle or format logic of its own.

## Entry points

- `src/gauntlet/cli.py::app` — the Typer application behind `gauntlet`
- `src/gauntlet/cli.py::toth_app` — the `gauntlet toth` subcommands

## Depends on

- issues, github — the issue sync after every phase command
- phases, verdict, scaffolding, flows, estimating — each command's behaviour
- config, state — `themis.toml` and `core/state.json`

## Layer

cli (`docs/architecture.md`): may depend on command and base modules.

## Flows

- [Issue sync after a phase command](issue-sync.md) — mapped here
- [Time estimate of a feature](estimate.md) — mapped here
- [Phase transitions, specify to done](phase-transitions.md) — mapped here
- [Verdict, every gate and rule against a change](verdict.md) — mapped here
