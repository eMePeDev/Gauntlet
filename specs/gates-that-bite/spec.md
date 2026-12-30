# Feature Specification: gates-that-bite

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

`gauntlet verdict` passes changes it promises to stop. On 2026-12-26, in
a throwaway clone with every feature in phase `done`, a staged change
that made `state.py` raise on import and added a failing test got
`Verdict: PASS`. So did a rewrite of an approved spec and plan.

This feature closes those gaps:

1. **Project checks.** The verdict runs the commands the project
   declares (tests, lint, types) and blocks on their exit codes.
2. **Active feature.** `phase-order` requires a feature that was in the
   implement phase when the change was made, not any past approval.
3. **Approved documents.** A spec, plan or task list changed after its
   approval blocks until it is approved again.
4. **Honest report.** A rule nothing checks prints `GUIDE`, not `PASS`,
   and one of those rules, the session handoff, gets a real check.
5. **Approval record.** The state says who approved each document, when,
   and whether it was done in an interactive terminal.
6. **Cleanup.** This repository's own leftovers that would weaken or
   confuse the new gates.

Continuous integration is a separate feature, by the user's decision.

Flows consulted: `toth/cli/verdict.md` (mapped for this feature),
`toth/cli/phase-transitions.md` and `toth/cli/issue-sync.md`.

## User Scenarios

- An agent breaks a test and pushes. The `pre-push` hook runs the
  project's checks, names the failing one, shows the end of its output
  and refuses the push.
- Every feature is `done` and someone edits source. The commit is
  refused, with the command that starts a feature.
- A feature is finished with `gauntlet done` and then pushed. The push
  passes, because each source commit was made while the feature was in
  the implement phase.
- An approved plan turns out to be wrong during implementation. The agent
  edits it, the next commit is refused, the user reviews the change and
  approves the new text. The feature stays in the implement phase and no
  document is regenerated.
- A maintainer reads the verdict and sees which rules were checked and
  which are only guidance for agents.
- A maintainer opens `core/state.json` and sees who approved the plan
  and whether that happened in a terminal or through an agent.
- A project that upgrades with features in progress is not blocked over
  documents approved before this feature existed.

## Functional Requirements

### Project checks

1. `themis.toml` accepts a `[checks]` table: each key names a check and
   each value is a command line, for example `tests = "uv run pytest -q"`.
   A value that is not a non-empty string is a configuration error that
   names the key.
2. A new built-in gate, `project-checks`, runs every declared command
   from the project root and passes only if all exit 0. It is `hard`
   by default.
3. It runs at stages `prepush` and `ci`, and so in `gauntlet done`. At
   `precommit` nothing is run and the report says when the checks run.
4. A failure names each failed check, its exit code and the last lines
   of its output. A command that cannot start, or exceeds the time limit,
   is a failure. The limit is 600 seconds per check, changeable in
   `themis.toml`.
5. With no `[checks]`, the gate prints `GUIDE` and says that no checks
   are declared. It never guesses a command.
6. `gauntlet init` writes a commented `[checks]` example in a new
   project. This repository declares its test suite.

### Active feature

7. At `precommit`, a source change needs at least one feature in phase
   `implement` with `tasks` approved. An approval on a `done` feature no
   longer counts.
8. At `prepush` and `ci`, each non-merge commit in the range that changes
   source is judged with `core/state.json` as it was in that commit or
   in its parent. A failure lists the offending commits.
9. A commit made before the project had a `core/state.json` is not
   judged by this gate.
10. What counts as source does not change.

### Approved documents

11. `refined`, `planned` and `approve` record the hash of the document
    as it is on disk at that moment. Today `planned` and `approve` keep
    the hash of the generated skeleton.
12. The hash of `tasks.md` ignores whether boxes are checked, so checking
    off a task is not a change to the approved list.
13. A new built-in gate, `approved-documents`, `hard` by default, fails
    when an approved document of a feature that is not `done` differs
    from its approved hash. It names the document and the command that
    approves it again.
14. `gauntlet reapprove <feature-id> <spec|plan|tasks>` approves the
    current text of an already approved document. It keeps the feature's
    phase, regenerates nothing, and refuses a document that was never
    approved or still holds clarification markers.
15. Approvals recorded before this feature have no such hash. They are
    not checked, and the gate's message counts them.

### Honest report

16. A rule whose `kind` has no evaluator prints `[GUIDE]`. In `--json`
    each result gains `"evaluated": true|false`; existing keys keep their
    meaning, so `passed` stays `true` for guidance.
17. The kind `handoff_log_required` gets an evaluator: when a change
    checks a box in `specs/<feature-id>/tasks.md`, that feature's
    `progress.md` must change too. The rule stays `soft`.
18. The scaffold's guardrail prose, `themis/README.md`, `docs/ENGINE.md`
    and the skills that describe the verdict say what is checked now.
    Guardrail prose already in this repository is corrected in place;
    `init` does not overwrite it in other projects.

### Approval record

19. Each approval records `approved_by`, the `git config user.name` of
    the machine, and `approved_via`: `terminal` when the command ran in
    an interactive terminal, `non-interactive` otherwise. The e-mail is
    never recorded, because `core/state.json` may be public.
20. `themis.toml` accepts `[approvals] require_terminal = true`. With it,
    the four approval commands refuse to run without an interactive
    terminal and ask for confirmation in one. The default is `false`.
21. The documentation states the limit: this is a record and a barrier
    against accidental approval, not proof of identity. A program can
    imitate a terminal or edit the state file.

### Cleanup of this repository

22. `themis.toml`: the project gets its name, `clarified` becomes
    `refined`, and the unread `[mimir]` and `[hub]` tables are removed.
    The second also publishes a local path.
23. `engine`, `init` and `issue-sync` are still in phase `implement` with
    every task checked. The user closes them with `gauntlet done` before
    the new `phase-order` is relied on: while one stays open, it covers
    any source change.

## Out of Scope

- Continuous integration and branch protection, a feature of their own.
- Requiring a commit to name its feature. That needs a `commit-msg` hook;
  with several features active, this gate cannot tell which one a change
  belongs to.
- Judging more than the last commit when a branch has no upstream yet.
  That is how the range is computed today; it belongs with CI.
- Preventing `--no-verify`, which only a server-side check can do.
- Checkers for the other guidance-only rules, and measuring coverage.
- Removing `require_approval` and `test_coverage_threshold`, which the
  engine loads and never uses, from the `themis.toml` schema.

## Open Questions

- **Should this repository require a terminal for approvals?** Today the
  user approves in chat and the agent runs the command, which
  `require_terminal = true` would refuse. **Resolved (user, 2026-12-29):**
  no. Leave it `false` here and rely on the record.
- **Should the checks also run on every commit?** This repository's suite
  took 43 seconds on 2026-12-26. **Resolved (user, 2026-12-29):** no, only
  on push and `done`; the `task-loop` skill already runs the suite for each task.
- **Should the two new gates block from the first release?** Projects
  that upgrade get `approved-documents` only for new approvals, and
  `project-checks` only once they declare a command. **Resolved (user,
  2026-12-29):** yes, `hard`; `[gates]` can relax them.
