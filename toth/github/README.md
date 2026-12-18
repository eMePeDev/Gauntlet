# Module: github

## Responsibility

`src/gauntlet/github.py`: the `gh` client and issue references. Every
call names its target repository explicitly; a failed or missing `gh`
becomes a `GhError` with the reason. It knows nothing about phases or
documents.

## Entry points

- `src/gauntlet/github.py::GhClient` — reads and writes on issues,
  labels and comments
- `src/gauntlet/github.py::parse_ref`,
  `src/gauntlet/github.py::validate_repo`,
  `src/gauntlet/github.py::default_repo` — issue references and target
  repositories

## Depends on

- nothing in Gauntlet; runs the `gh` CLI

## Layer

base (`docs/architecture.md`): depends only on base modules.

## Flows

- [Issue sync after a phase command](../cli/issue-sync.md) — passes
  through this module (every GitHub call)
