---
actual:
  lead_time_hours: 361.0
  phase_hours: {specify: 0.9, planned: 0.1, tasks: 0.0, implement: 360.0}
  agent_minutes: 44
  files_changed: 21
  lines_changed: 2320
  languages: [markdown, python, toml]
  areas: [.claude/commands, cli, docs, root, src/gauntlet, tests]
  source: git
  at: '2026-12-31T18:31:04Z'
---

## Key points

- The lead time is not what the work took: its commits run from 14:34 to 18:13
  (UTC-3) on 2026-12-16, and the feature then stayed open until
  `gauntlet done` was run on 2026-12-31.
- It has no tags on purpose, so it is never the basis of an estimate. Do
  not add tags without a lead time that reflects the work.
