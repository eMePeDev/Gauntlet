---
actual:
  lead_time_hours: 361.5
  phase_hours: {specify: 1.4, planned: 0.1, tasks: 0.0, implement: 360.0}
  agent_minutes: 19
  files_changed: 55
  lines_changed: 5276
  languages: [markdown, powershell, python, shell, toml, yaml]
  areas: [.claude/commands, .claude/skills, cli, core/memory, docs, docs/backlog, root, scripts, src/gauntlet, tests, themis]
  source: git
  at: '2026-12-31T18:27:35Z'
---

## Key points

- The lead time is not what the work took: its commits run from 14:03 to 17:30
  (UTC-3) on 2026-12-16, and the feature then stayed open until
  `gauntlet done` was run on 2026-12-31.
- It has no tags on purpose, so it is never the basis of an estimate. Do
  not add tags without a lead time that reflects the work.
