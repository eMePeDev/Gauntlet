---
name: task-loop
description: Implement one task of a Gauntlet feature end to end — read the handoff record and the guardrails for the phase, implement only that task, prove its definition of done with the real command, update progress.md and cost.md, check the box, make exactly one commit, sync the linked issue. Use for every task of a feature in the implement phase, and whenever the user says "start task A", "next task", "implement the tasks", "começar task A", "próxima task", "pode fazer todas as tasks em sequência".
user-invocable: true
---

# task-loop — one task, start to commit

Goal: the task is implemented, demonstrated, recorded and committed alone,
so the next agent (or person) can pick up the following task cold.
`docs/ENGINE.md` is the contract for every `gauntlet` command named here;
if this skill and ENGINE.md disagree, ENGINE.md wins.

## When to use

A feature is in phase `implement` (`core/state.json`) and its
`specs/<feature-id>/tasks.md` has an unchecked `- [ ]` task. Run this loop
once per task. To do several tasks in a row, run it again for each one:
never merge two loops into one.

## Steps

1. **Pick the task.** Read `core/state.json` and find the feature in
   `implement` (ask the user if there are several and they named none).
   Read `specs/<feature-id>/progress.md` — the handoff record: its newest
   entry says what is broken, skipped or pending — then `tasks.md`. Take
   the task the user named, else the first unchecked one. If an earlier
   task is still unchecked, say so before starting.
2. **Read the guardrails for this work.** Every `themis/rules/**/*.yaml`
   whose `applies_to.phase` includes `implement`, `testing` or `commit`,
   plus every one that declares no `applies_to`, and the paired
   `themis/rules/GR-*.md` prose for each. Read
   `core/memory/constitution.md`. Select guardrails this way every time —
   never from memory of a previous task.
3. **Start the clock.** `date -u +%Y-%m-%dT%H:%M:%SZ`, plus the token
   figure if one is available (see the `spec-cost-tracking` skill).
4. **Implement only this task**, matching `docs/ENGINE.md` for anything it
   specifies. Before editing existing code, read the `toth/` flow
   documents the plan's "Flows affected" lists for it (the `toth` skill,
   Consult); when the task changes a flow's behaviour, update that
   document — and its `verified_at` — in this task's commit. Anything the task does not cover — a bug spotted in
   passing, a design choice the plan left open, a change in another
   project — stop and ask the user, or note it for `progress.md`.
5. **Test and demonstrate.** Run the project's full test suite. Then
   demonstrate the task's own **DoD** from `tasks.md` by actually running
   the command or flow it names, in a throwaway directory or clone when it
   writes anything. Having written the code is not evidence that it works.
   If the DoD cannot be shown, the task is not done: say why.
6. **Update the handoff record.** Add an entry at the top of
   `specs/<feature-id>/progress.md` (create it with a short header if
   missing): `## <date> — task <id> done`, then **Done**, **Broken,
   skipped or pending**, **Current state**, **Next**.
7. **Record the cost.** Append the implement row for this task to
   `specs/<feature-id>/cost.md`, per the `spec-cost-tracking` skill.
8. **Check the box** of this task, and only this task, in `tasks.md`.
9. **Commit once.** Stage exactly this task's files (look at
   `git status` — another session may have changes in the same folder;
   never stage what is not this task's). One commit, message in the
   project's commit format, through the hooks. If the verdict blocks,
   follow the `verdict-triage` skill, fix the cause and commit again.
10. **Sync the issue.** If the feature has an `issue` in
    `core/state.json` and `themis.toml` has `[github] issues = true`, run
    `gauntlet sync <feature-id>` so the issue's checklist follows.

Then report to the user: what was done, how the DoD was shown, anything
pending — and stop, unless the user asked for the tasks in sequence.

## Never

- `git commit --no-verify`, or editing hooks or gates to get a commit
  through. A gate is relaxed only by the user's decision.
- Two tasks in one commit, or one task across several commits.
- Write the clarification-marker text (the bracketed "needs
  clarification" placeholder the templates use) anywhere under `specs/`,
  even quoted in a note: the `clarifications-resolved` gate matches it
  literally and blocks every commit in the project.
- Approve anything (`gauntlet refined`, `planned`, `approve`, `reapprove`) or run
  `gauntlet done`: those are the user's call.
- Check a box whose DoD was not demonstrated.

## Done when

The task's box is checked, `progress.md` and `cost.md` describe it, the
suite passes, the DoD was shown, and exactly one new commit contains all
of it — with the linked issue synced when sync is on.
