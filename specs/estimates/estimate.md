---
tags:
  area: [cli, state, scaffold, skills]
  kind: [new-command, new-skill]
  language: [python]
  integration: [git]
size: L
estimates:
  tasks:
    lead_time_hours: [7.6, 29.3]
    basis: [flow-map, architecture-rules, agent-skills, plugins, gh-paginate-comments]
    calibration: 1.0
    at: '2026-12-26T02:24:18Z'
actual:
  lead_time_hours: 146.0
  phase_hours: {specify: 4.2, planned: 21.3, tasks: 104.1, implement: 16.5}
  agent_minutes: 27
  files_changed: 36
  lines_changed: 2580
  languages: [markdown, python, toml, yaml]
  areas: [.claude/commands, .claude/skills, cli, docs, src/gauntlet, tests, themis/rules, toth, toth/cli]
  ratio: {tasks: 7.91}
  source: git
  at: '2026-12-26T18:22:05Z'
---

## Key points

- 104 of the 146 hours were a pause between the task list and the first
  task; another 25 were waits before the plan and before the task list.
- The agent worked 27 minutes in all: the eight tasks were done within 40
  minutes of each other, then 16 hours passed until `done`.
- The estimate missed (×7.91) because none of the five features behind it
  had a pause this long, and tags and size do not predict one. It was also
  made during the last task, so it says nothing about estimating early.
- What needed rework was measuring, not code volume: times missing from
  the state had to come from git and `cost.md`, and the calibration rule
  in the spec would have undone itself.
- The tags left out `docs`, `themis/rules` and `toth`: a new command here
  also changes the contract, a guardrail and the flow maps.
