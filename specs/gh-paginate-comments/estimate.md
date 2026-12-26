---
tags:
  area: [github]
  kind: [bug-fix]
  language: [python]
  integration: [gh]
size: S
actual:
  lead_time_hours: 14.5
  phase_hours: {specify: 2.5, planned: 0.2, tasks: 1.3, implement: 10.4}
  agent_minutes: 5
  files_changed: 4
  lines_changed: 243
  languages: [markdown, python]
  areas: [cli, tests, toth/cli]
  source: git
  at: '2026-12-19T17:41:29Z'
---

## Key points

- One task of about 3 minutes; the other 14 hours were waiting: 2.5 for the
  spec's approval and more than 10 between the finished fix and `done`.
- The size fits the work (4 files, 243 lines), but not the lead time: for a
  small fix, what decides is how soon each approval comes.
- The fake `gh` used by the tests had to learn the new call, and the real
  one was needed to confirm paging on an issue with 161 comments.
