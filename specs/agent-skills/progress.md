# Progress: agent-skills

Handoff record for the `implement` phase. Read this before starting work
on `agent-skills`; update it after every implemented task (newest first).

## 2026-12-17 — task A done

**Done**
- `scaffold/managed/dot-claude/skills/task-loop/SKILL.md`: the ten steps
  (pick the task from the handoff record, read the guardrails whose
  `applies_to.phase` includes implement/testing/commit plus unscoped ones,
  start the clock, implement only the task, full suite + real DoD,
  progress entry, cost row, check the box, one commit staging only this
  task's files, `gauntlet sync`), a *Never* list and *Done when*.
  Refreshed into `.claude/skills/` by `gauntlet init`.
- `tests/test_scaffold_skills.py`: front matter parses, `name` equals the
  folder, `description` non-empty, `user-invocable: true` for the new
  skills, no `GR-` id in any scaffold skill. `test_init_claude.py`
  expects the three skills.
- Scaffold `gauntlet-implement` wrapper points to `task-loop`.
  ENGINE.md `init` section lists the shipped skills and their shape rule.
- Removed the temporary `task-diff-sync = "soft"` override from
  `themis.toml` (added by the `plugins` work until this first task was
  checked), so the gate is hard again.
- DoD: suite 214 passed; planting a `GR-` id in `task-loop` failed exactly
  `test_guardrails_by_tag_never_by_id[task-loop]` (then reverted);
  `gauntlet init --no-deps` in a temp repo created
  `.claude/skills/task-loop/SKILL.md`; a second `init` here created or
  refreshed nothing.

**Broken, skipped or pending**
- `gauntlet init` here also installed the `cartographer` plugin (pending
  from `plugins` task C), as that feature documents.
- Every commit in this repo is authored as `<user>@<private IP or local
  hostname>` because git has no `user.email` configured; it is already in
  the public history. Task D's `public-push-check` will report it; fixing
  it is the user's call (`git config user.email`).
- Parallel features: a phase template generated for one feature carries
  the clarification markers and blocks every commit of the project until
  filled in; seen twice on 2026-12-16/17. Candidate feature: scope
  `clarifications-resolved` to approved or being-approved documents.

**Current state**
- `task-loop` shipped and in use from task B on.

**Next**
- Task B: `verdict-triage` skill, demonstrated on reproduced blocks in a
  throwaway clone.
