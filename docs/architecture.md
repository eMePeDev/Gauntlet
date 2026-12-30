# Gauntlet Architecture

<!--
This file is the project's architecture contract. Code follows it;
changing the architecture means changing this document first, with the
user's approval. `gauntlet init` wrote it once and never overwrites it.
-->

## Style

Layered: a thin command-line entry point on top of command modules, which
sit on base modules. Each layer imports only from the layers below it, so
a base module can be reasoned about and tested without the commands that
use it, and the CLI is the only place that wires commands together.

## Layers

| Layer | Paths | May depend on |
|---|---|---|
| base | `src/gauntlet/__init__.py`, `state.py`, `config.py`, `rules.py`, `templates.py`, `layout.py`, `github.py`, `boundaries.py`, `toth.py`, `estimates.py`, `checks.py` (all under `src/gauntlet/`) | base |
| command | `src/gauntlet/` `phases.py`, `verdict.py`, `gates.py`, `issues.py`, `scaffolding.py`, `plugins.py`, `flows.py`, `estimating.py` | command, base |
| cli | `src/gauntlet/cli.py` | command, base |

The scaffold (`src/gauntlet/scaffold/`) is data shipped to adopting
projects, not code of any layer.

## Dependency rule

Dependencies point down: a base module never imports a command module or
`cli`; a command module never imports `cli`. Enforced by the project
guardrail `GR-import-layers` (kind `import_boundaries`, hard) on every
line a commit adds.

## Where things go

- A new `gauntlet` subcommand: its argument parsing and output in
  `cli.py`; its behaviour in a command module (an existing one when it
  extends that command's flow, a new one otherwise).
- On-disk formats, schemas and paths (state, config, rules, templates,
  folder names): base modules. A pure function with no project knowledge
  (such as `boundaries.py`'s import parsing) is base too.
- The Toth knowledge base's on-disk format (`toth/` flow documents,
  front matter, index, references): `toth.py`; the `gauntlet toth`
  subcommands' behaviour: `flows.py`.
- `estimate.md`'s format and the arithmetic of estimates (pure):
  `estimates.py`; gathering its inputs from state and git, and the
  `gauntlet estimate` behaviour: `estimating.py`.
- GitHub access: `github.py` (the `gh` client); issue content and sync
  logic: `issues.py`.
- Verdict gates and rule-kind evaluators: `gates.py`; their orchestration
  and output: `verdict.py`.
- Running one of the project's own checks (process, time limit,
  environment): `checks.py`; which checks run and when: the
  `project-checks` gate in `gates.py`.
- Files shipped to adopting projects: `src/gauntlet/scaffold/`
  (`user/` created once, `managed/` refreshed), never generated in code.
- Before adding a helper, search for an existing one: `gates._run_git`
  is the git runner, `layout` holds every path constant.

## Exceptions

None.
