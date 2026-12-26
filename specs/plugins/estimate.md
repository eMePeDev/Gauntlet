---
tags:
  area: [init, scaffold]
  kind: [dependency-install]
  language: [python]
  integration: [claude-code, node, bun, headroom]
size: L
actual:
  lead_time_hours: 31.6
  phase_hours: {specify: 22.8, planned: 0.0, tasks: 0.0, implement: 8.7}
  agent_minutes: 1
  files_changed: 12
  lines_changed: 1195
  languages: [json, markdown, python, toml]
  areas: [.claude, cli, docs, src/gauntlet, tests, themis]
  source: git
  at: '2026-12-18T05:23:22Z'
---

## Key points

- Waiting weighed most: 22.8 of the 31.6 hours came before the approved
  tasks were committed, and 8 more passed between the last task and
  `done`.
- The surprise came from the outside tool, at the first real run: a
  marketplace declared only in settings is not registered with the
  `claude` CLI, so all three installs failed and task C grew a fix.
- One plugin could not be verified until Claude Code itself was updated.
- Installing third-party tools needs a fake runner for the tests and a
  real run to believe them; plan for both.
- `agent_minutes` is not usable here: most `cost.md` rows have no start.
