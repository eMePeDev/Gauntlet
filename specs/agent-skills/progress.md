# Progress: agent-skills

Handoff record for the `implement` phase. Read this before starting work
on `agent-skills`; update it after every implemented task (newest first).

## 2026-12-17 — task B done

**Done**
- `scaffold/managed/dot-claude/skills/verdict-triage/SKILL.md`: how to
  read `[PASS|BLOCK|WARN] (<strictness>) <id>` lines and which range each
  stage judges; a table for the five built-in gates (blocks when / how to
  find it / fix that keeps the gate meaningful), written from
  `src/gauntlet/gates.py`; the three evaluated rule-pack kinds (incl. that
  `commit_message_pattern` reads the latest existing commit); relaxing a
  gate only by the user, as a dated `[gates]` override with its removal
  condition; *Never* and *Done when*. Refreshed here by `gauntlet init`.
- Tests: `verdict-triage` must be user-invocable, and a new test checks
  the skill names every gate id in `verdict._BUILTIN_GATES` and every
  kind in `gates._RULE_EVALUATORS`, so a new gate fails until the skill
  covers it. ENGINE.md lists the skill.
- The front-matter test caught a real defect on the first run: the
  description's `"Verdict: FAIL"` made the YAML invalid; the description
  is now quoted.
- DoD: in a throwaway clone with the hooks from `gauntlet init`, a source
  file with no test was blocked by `constitution-compliance`; the skill's
  steps (reproduce, locate with `git diff --cached --name-only`, add the
  test) gave PASS and the commit went through. A `specs/` note quoting
  the marker was blocked by `clarifications-resolved`; locating it with
  the skill's grep and rewording it gave PASS and the commit went
  through. No `--no-verify`. Suite: 218 passed.

**Broken, skipped or pending**
- The demo test added in the clone was a placeholder, which the skill
  itself forbids in real work; it only exercised the path-match rule.
- Still open from task A: the author e-mail on every commit, and the
  cross-feature template block of `clarifications-resolved`.

**Current state**
- `task-loop` and `verdict-triage` shipped.

**Next**
- Task C: `add-guardrail` skill, demonstrated in a temp project.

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
