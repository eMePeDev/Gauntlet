---
tags:
  area: [verdict, state, cli, scaffold]
  kind: [rule-kind, new-command, bug-fix]
  language: [python]
  integration: [git]
size: L
estimates:
  specify:
    lead_time_hours: [7.6, 31.6]
    basis: [flow-map, estimates, architecture-rules, gh-paginate-comments, plugins]
    calibration: 1.0
    at: '2026-12-26T18:28:44Z'
  tasks:
    lead_time_hours: [7.6, 31.6]
    basis: [flow-map, estimates, architecture-rules, gh-paginate-comments, plugins]
    calibration: 1.0
    at: '2026-12-30T01:10:41Z'
actual:
  lead_time_hours: 127.3
  phase_hours: {specify: 78.1, planned: 0.6, tasks: 4.7, implement: 43.9}
  agent_minutes: 41
  files_changed: 49
  lines_changed: 1732
  languages: [markdown, python, toml, yaml]
  areas: [.claude/commands, .claude/skills, cli, docs, root, src/gauntlet, tests, themis, themis/rules, toth/cli]
  ratio: {specify: 6.49, tasks: 6.49}
  source: state
  at: '2027-01-01T01:45:40Z'
---

## Key points

- The agent worked 41 minutes out of 127.3 hours. Waiting for the spec's
  approval took 78.1 hours, and waiting for the user to close three old
  features, which task F needed, took about 36.
- That second wait was known from the plan. Asking for it when the tasks
  were approved would have saved it.
- The estimate missed by ×6.49, as `estimates` did by ×7.91, for the same
  reason: lead time here depends on when the user answers, not on size.
- Turning the gates on exposed old state: features finished but never
  closed, and approvals recorded before documents had a hash.
