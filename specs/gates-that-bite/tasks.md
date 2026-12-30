# Tasks: gates-that-bite

Generated from `specs/gates-that-bite/plan.md`. Check off tasks as you
implement them — `gauntlet verdict` checks these boxes against your diff.

Each task is one commit, run through the `task-loop` skill. In that same
commit it updates `docs/ENGINE.md`, the `toth/cli/` maps that cover what it
changes, and the scaffold skills that list gates or rule kinds (refreshed
here with `gauntlet init`). Demonstrations run in throwaway repositories.
"Suite passes" means the full test suite.

- [x] **A — Say what was not checked.** (FR16, FR17)
      `passed` may be `None` for a gate or evaluator that checked nothing;
      `GateResult.evaluated`; `[GUIDE]` in the text report and `evaluated`
      in `--json`. Evaluator for `handoff_log_required`. The
      `add-guardrail` and `verdict-triage` skills and the guardrail prose
      that quotes the old `PASS` line are updated.
      **DoD:** tests show that a kind with no evaluator prints `[GUIDE]`,
      has `passed: true` and `evaluated: false`, and never blocks, even
      when set to `hard`; that every existing JSON key keeps its value;
      that a newly checked box warns without that feature's `progress.md`
      and passes with it, and that another feature's `progress.md` does
      not count. On this repository the verdict prints `[GUIDE]` for
      exactly 9 rules. Suite passes.
- [ ] **B — Run the project's checks.** (FR1–FR6)
      New base module `src/gauntlet/checks.py`, added to
      `docs/architecture.md` and `GR-import-layers`. `[checks]` and
      `[verdict] check_timeout_seconds` in `config.py`. Gate
      `project-checks`, including the uncommitted-changes note and the
      recursion guard. Commented example in the scaffold's `themis.toml`.
      **DoD:** tests cover a passing check; a failing one, with name, exit
      code and last lines; two failures reported together; a command that
      does not exist; a timeout that also ends a child process; an invalid
      value naming its key; `[GUIDE]` with no table and at `precommit`,
      where a marker file proves that nothing ran; Git's repository
      variables absent from the command's environment; and recursion
      failing instead of looping. A configuration without the new tables
      saves unchanged. In a temporary repository with a bare remote, a real
      `git push` is refused while a test fails and accepted once it is
      fixed, also from a git worktree. Suite passes.
- [ ] **C — Require an active feature.** (FR7–FR10)
      One shared range helper in `gates.py`; `phase-order` judges the
      staged change against the current state, and a range commit by
      commit.
      **DoD:** tests show that with every feature `done` a staged source
      change blocks; that a feature implemented, finished and then pushed
      passes; that a source commit made after `done` blocks and is named by
      sha and subject; and that a local squash of a whole feature, a merge
      commit, a commit older than the state file and an empty range do not
      block. The reproduction of 2026-12-26 now prints `Verdict: FAIL`.
      Suite passes.
- [ ] **D — Protect approved documents.** (FR11–FR15)
      `approval_hash` and the new optional `ArtifactState` fields;
      `run_approve` behind `refined`, `planned` and `approve`; the
      `approved-documents` gate; `gauntlet reapprove`. Read
      `toth/cli/estimate.md` first: `approved_at` keeps its meaning.
      **DoD:** tests show, for each of the three documents, that an edit
      after approval blocks with the document and the command named, and
      that `reapprove` clears it with phase, `approved_at` and document
      text unchanged; that checking boxes does not block but changing a
      task's text does; that a deleted document blocks; that `done`
      features are not judged; and that approvals with no hash are counted,
      not judged. `reapprove` refuses a document never approved or holding
      a clarification marker. This repository's `core/state.json` loads and
      saves byte-identical. Suite passes.
- [ ] **E — Record who approved.** (FR19–FR21)
      `approved_by`, `approved_via` and `[approvals] require_terminal`,
      applied to `refined`, `planned`, `approve` and `reapprove`.
      **DoD:** tests cover both values of `approved_via`; a missing git
      name leaving the field out; no e-mail in the state file; and, with
      `require_terminal`, a refusal without a terminal that leaves the
      state byte-identical, plus accepting and declining the confirmation
      in a terminal. ENGINE.md states that this is a record, not proof of
      identity. Suite passes.
- [ ] **F — Turn it on here.** (FR18, FR22, FR23)
      **Needs the user first:** `engine`, `init` and `issue-sync` closed
      with `gauntlet done`. `themis.toml` cleaned up, with `[checks] tests`
      declared. Remaining stale prose corrected in `themis/README.md` and
      the guardrails, in the scaffold and here.
      **DoD:** no document still says that no verdict engine exists or that
      an evaluated kind has no automated check, shown by a search. In a
      clone of this repository with this feature also set to `done`, a
      source change is refused at commit. A failing test is refused by
      `gauntlet verdict --stage prepush`, and the unchanged tree passes it.
      The suite passes when run by the gate itself.
