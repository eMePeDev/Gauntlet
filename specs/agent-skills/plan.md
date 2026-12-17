# Implementation Plan: agent-skills

**Depends on:** `specs/agent-skills/spec.md` (must be refined and approved)

## Approach

No engine code changes: four Markdown skills in the scaffold, one test
module, and small wiring edits. Every skill is a managed file, written in
`src/gauntlet/scaffold/managed/dot-claude/skills/<name>/SKILL.md` and
copied into this repository by `gauntlet init` (FR1), so the drift test
keeps both in step.

1. **Shared shape** (FR2, FR3). Front matter:

   ```yaml
   ---
   name: <folder name>
   description: <when to use it, with the phrases a user would say, EN + PT>
   user-invocable: true
   ---
   ```

   Body sections, in this order: *When to use*, *Steps* (numbered, each
   naming the exact command or file), *Never* (the hard limits), *Done
   when*. Kept short — under ~150 lines each — since a skill is loaded
   into the agent's context whole. Guardrails are referred to only by
   selection (`themis/rules/*.yaml` whose `applies_to.phase` includes the
   phase, plus those without `applies_to`), never by id.

2. **`task-loop`** (FR4). Steps:
   1. read `core/state.json` and pick the feature in `implement`; read its
      `progress.md` (the handoff record) and `tasks.md`; take the first
      unchecked task (say so if an earlier one is still unchecked);
   2. read every guardrail scoped to `implement` (selection rule above)
      and the constitution;
   3. note the UTC start time;
   4. implement only that task; anything outside it → stop and ask;
   5. run the project's test command and demonstrate the task's own DoD
      with the real CLI (never infer success from having written code);
   6. update `progress.md` with the four fields (done / broken or pending
      / current state / next), newest entry first;
   7. append the implement row to `cost.md` (per `spec-cost-tracking`);
   8. check the task's box;
   9. one commit through the hooks; on a block, use `verdict-triage`;
   10. if the feature is linked to an issue and `[github] issues = true`,
       `gauntlet sync <feature-id>`.
   *Never:* `--no-verify`; the literal clarification-marker text under
   `specs/`; approvals or `gauntlet done` (the user's call); two tasks in
   one commit.

3. **`verdict-triage`** (FR5). A table per gate — trigger, how to locate
   it, the fix that keeps the gate meaningful — built from the gate code
   in `src/gauntlet/gates.py` and this repository's history:
   - `phase-order`: source changed with no feature whose `tasks` is
     approved → finish the lifecycle, don't fake an approval;
   - `clarifications-resolved`: the marker text anywhere under `specs/`,
     including notes that merely quote it → resolve or reword;
   - `task-diff-sync`: a feature in `implement` with no checked task →
     check off the task this change implements, or ask about features
     approved but not started;
   - `constitution-compliance`: source without a test change → add the
     real test;
   - `secret-scan`: a credential-shaped string → remove a real secret
     from history; for a test fixture, build it by concatenation;
   - rule packs (`[BLOCK]`/`[WARN]` with a `GR-` id): read that rule's
     `.md` for intent; soft ones are warnings to weigh, not to silence.
   Then re-run `gauntlet verdict --stage precommit` and retry the commit.
   Relaxing a gate: only on the user's decision, as a `themis.toml`
   `[gates]` override with a dated comment and its removal condition.

4. **`add-guardrail`** (FR6). Steps: gather id/description/strictness/
   `applies_to`/enforcement; refuse a missing `GR-` prefix or an existing
   id; validate `applies_to` keys against the constitution's "Guardrail
   scoping" list (read at run time, not copied into the skill); choose a
   `kind`: one of the three the verdict evaluates
   (`commit_message_pattern`, `path_requires_companion`,
   `diff_size_limit`, with their `params`), or a descriptive kind that is
   guidance only — and say which; write `themis/rules/GR-<id>.yaml` and
   `GR-<id>.md` (Status / Guardrail / Rationale / Enforcement); run
   `gauntlet verdict --stage precommit` to confirm the YAML loads.

5. **`public-push-check`** (FR7). Read-only steps:
   1. `gh repo view <owner>/<name> --json visibility` for the push remote
      (stop if not public: nothing to check);
   2. what would be published: `git log <remote>/<branch>..HEAD` and the
      added lines of `git diff <remote>/<branch>..HEAD`; with
      `[github] issues = true`, the spec/plan/tasks of linked features;
   3. scan the added lines for the user's home path, e-mail addresses
      (ignoring `example.com`/`example.org` and GitHub `noreply`), private
      IP ranges and local hostnames; credentials are left to `gauntlet
      verdict --stage prepush` (`secret-scan`), not re-implemented;
   4. compare `git log --format='%an <%ae>'` of the new commits with the
      remote's history: only identities never published before are new;
   5. report file:line per finding and stop for the user's decision; or
      say "nothing found". Never push, amend or rewrite.

6. **Tests** (FR9) — `tests/test_scaffold_skills.py`: for every
   `scaffold/managed/dot-claude/skills/*/SKILL.md`: front matter parses as
   YAML, `name` equals the folder, `description` is non-empty, no
   `GR-<id>` (regex `GR-[a-z0-9]`) in the file; the four new skills have
   `user-invocable: true`. `tests/test_init_claude.py`'s expected skill
   set grows to six. The drift test already covers the copies here.

7. **Wiring** (FR8). Scaffold `gauntlet-implement` wrapper: "follow the
   `task-loop` skill for each task". Scaffold `themis/README.md`, "Adding
   a new guardrail": "the `add-guardrail` skill does these steps".
   `AGENTS.md` (this repository's own, user-owned): mention `task-loop`
   in "How to do the work" and `public-push-check` before pushing.
   `docs/ENGINE.md` `init` section: name the skills `init` ships.

8. **Dogfood.** Each task ships its skill, so later tasks use earlier
   ones: tasks after A run through `task-loop`; `verdict-triage` is
   checked against a block reproduced in a throwaway clone;
   `add-guardrail` creates a sample guardrail in a temp project set up by
   `gauntlet init` and the verdict loads it; `public-push-check` runs on
   this repository before the feature's push.

### Suggested task slices

- **A** — `task-loop`, the skill test module, the `gauntlet-implement`
  wrapper wiring, ENGINE.md's list of shipped skills.
- **B** — `verdict-triage`, demonstrated on a reproduced block.
- **C** — `add-guardrail` and the `themis/README.md` pointer,
  demonstrated in a temp project.
- **D** — `public-push-check`, the `AGENTS.md` pointers, `uv build`
  wheel check, run on this repository before pushing.

## Affected areas

- New: `src/gauntlet/scaffold/managed/dot-claude/skills/{task-loop,verdict-triage,add-guardrail,public-push-check}/SKILL.md`
  and their copies in `.claude/skills/`; `tests/test_scaffold_skills.py`.
- Changed: scaffold `dot-claude/commands/gauntlet-implement.md` and
  `themis/README.md` (and their copies here), `tests/test_init_claude.py`,
  `docs/ENGINE.md` (`init` section), `AGENTS.md`.
- Untouched: everything under `src/gauntlet/*.py` (no engine change),
  `spec-cost-tracking` and `harness-bootstrap`.

## Risks

- **Skills go stale against the code.** `verdict-triage` describes gates
  and `add-guardrail` the evaluated kinds; a gate change could leave them
  wrong. Mitigation: they point to `src/gauntlet/gates.py` /
  `docs/ENGINE.md` as the source of truth and say "if this table
  disagrees, ENGINE.md wins"; the constitution's vocabulary is read at
  run time rather than copied.
- **The no-id rule fights precision.** A skill can't say "the handoff
  guardrail" by id; it must make the agent read every guardrail for the
  phase. That is the intended trade-off (constitution), and the test
  enforces it.
- **Context cost.** Four more skills are loaded only when invoked; each is
  kept short.
- **False positives in `public-push-check`.** Test fixtures use
  `example.com` addresses and fake keys; the skill ignores the reserved
  example domains and leaves credentials to `secret-scan`, which already
  handles fixtures. Findings are reported for a decision, never acted on.
- **Descriptions that trigger too often.** A vague description makes the
  assistant load a skill for unrelated work; each names its precise
  situation (a blocked commit, a push to a public repository, …).
- **Public content.** This feature is linked to issue #2: the plan and
  task list are published there as phases are approved.
