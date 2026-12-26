---
tags:
  area: [skills, scaffold]
  kind: [new-skill]
  language: [markdown]
  integration: []
size: M
actual:
  lead_time_hours: 29.3
  phase_hours: {specify: 24.1, planned: 0.0, tasks: 0.0, implement: 5.2}
  agent_minutes: 10
  files_changed: 18
  lines_changed: 827
  languages: [markdown, python, toml]
  areas: [.claude/commands, .claude/skills, docs, docs/backlog, root, src/gauntlet, tests, themis]
  source: git
  at: '2026-12-18T02:44:26Z'
---

## Key points

- Waiting was almost all of it: 24 of the 29.3 hours passed before the
  tasks were approved. The four skills were then built and committed in
  about 30 minutes.
- Spec, plan and tasks approvals reached git in one commit, so the split
  between those three phases is not known.
- Every task's DoD needed a real demonstration: commits blocked by the
  hooks, then fixed, in throwaway clones.
- Working in parallel with `plugins` in the same folder got in the way: one
  feature's unfilled template blocks every commit of the project.
