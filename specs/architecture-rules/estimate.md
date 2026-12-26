---
tags:
  area: [verdict, scaffold, skills]
  kind: [rule-kind, new-skill]
  language: [python]
  integration: []
size: L
actual:
  lead_time_hours: 6.6
  phase_hours: {specify: 0.3, planned: 0.0, tasks: 4.5, implement: 1.8}
  agent_minutes: 12
  files_changed: 25
  lines_changed: 1286
  languages: [markdown, python, yaml]
  areas: [.claude/skills, cli, docs, src/gauntlet, tests, themis/rules]
  source: git
  at: '2026-12-18T14:05:28Z'
---

## Key points

- 4.5 of the 6.6 hours were a pause between the task list and the first
  task; the five tasks then took under an hour.
- About half of the agent's 12 minutes went to the import resolver: Python,
  JS/TS and Java/Kotlin each resolve differently, with their own tests.
- No surprise from outside: no external tool was involved, and the design
  settled in the plan held, except for where one class lives.
- Built and shipped to adopters in one go: rule kind, template, skill and
  dogfood.
