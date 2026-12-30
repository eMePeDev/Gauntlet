---
module: cli
flow: verdict
covers:
  - "src/gauntlet/cli.py"
  - "src/gauntlet/verdict.py"
  - "src/gauntlet/gates.py"
  - "src/gauntlet/rules.py"
  - "src/gauntlet/checks.py"
  - "src/gauntlet/boundaries.py"
verified_at: abb89a45da3bd1ba5d6fc8dc860dee5819754ddc
tests:
  - "tests/test_verdict.py"
  - "tests/test_gates.py"
  - "tests/test_checks.py"
  - "tests/test_approved_documents.py"
  - "tests/test_phase_order_range.py"
  - "tests/test_not_evaluated.py"
  - "tests/test_rules.py"
  - "tests/test_toth_rules.py"
  - "tests/test_import_boundaries_verdict.py"
  - "tests/test_boundaries.py"
  - "tests/test_init_hooks.py"
---
# Flow: Verdict, every gate and rule against a change

## Purpose

Judge a change against the built-in gates and the project's rule
packs, print one line per check, and exit 1 when a `hard` one fails. The
git hooks run it on every commit and push, and `gauntlet done` runs it
before finishing a feature.

## Entry point

`src/gauntlet/cli.py::verdict`, called by a person, by the `pre-commit`
hook (`--stage precommit`) and by the `pre-push` hook (`--stage prepush`).
`src/gauntlet/phases.py::run_done` calls
`src/gauntlet/verdict.py::run_verdict` directly with stage `ci`.

## Steps

1. Turn the stage into a diff mode: `precommit` reads the staged index;
   `prepush`, `ci` and any unknown stage read a commit range —
   `src/gauntlet/verdict.py::run_verdict`.
2. Load `core/state.json` and `themis.toml` from the working tree —
   `src/gauntlet/state.py::ProjectState.load`,
   `src/gauntlet/config.py::GauntletConfig.load`.
3. Run the seven gates in order, each returning passed and a message:
   - `src/gauntlet/gates.py::gate_phase_order`: with source staged, some
     feature must be in phase `implement` with `tasks` approved. In range
     mode each source commit is judged by the state file as of that
     commit or its parent —
     `src/gauntlet/gates.py::_published_commits`,
     `src/gauntlet/gates.py::_commit_covered`;
   - `src/gauntlet/gates.py::gate_approved_documents`: every approved
     document of a feature not `done` must still hash to what was
     approved — `src/gauntlet/state.py::approval_hash`;
   - `src/gauntlet/gates.py::gate_clarifications_resolved`: scans every
     `specs/**/*.md`, not only changed ones;
   - `src/gauntlet/gates.py::gate_task_diff_sync`: with source changed,
     every feature in phase `implement` needs one checked box;
   - `src/gauntlet/gates.py::gate_constitution_compliance`: with source
     changed and `requires_tests` set, some changed path must contain
     `test`; no test is run;
   - `src/gauntlet/gates.py::gate_secret_scan`: matches credential
     patterns on added lines;
   - `src/gauntlet/gates.py::gate_project_checks`, last: in range mode,
     runs each command under `[checks]` one at a time and needs all to
     exit 0; checks nothing at `precommit` or with none declared —
     `src/gauntlet/checks.py::run_check`.
4. Load the rule packs, built-in first, a project file replacing a
   built-in of the same id — `src/gauntlet/rules.py::load_rule_packs`.
5. Evaluate each rule by its `kind`; a kind with no evaluator passes with
   "no automated checker" and is marked as not evaluated —
   `src/gauntlet/gates.py::evaluate_rule`. A gate or evaluator says so by
   returning `None` instead of a bool; `src/gauntlet/verdict.py::_result`
   turns that into `passed: true, evaluated: false`.
6. Give each result its strictness: `[gates]` in `themis.toml`, else
   `hard` for a gate and `default_strictness` for a rule —
   `src/gauntlet/config.py::GauntletConfig.strictness_for`.
7. Print the results as text or JSON, and exit 1 if any failed `hard` —
   `src/gauntlet/verdict.py::format_human`,
   `src/gauntlet/verdict.py::format_json`,
   `src/gauntlet/verdict.py::verdict_passed`.

The changed paths and lines come from
`src/gauntlet/gates.py::changed_files`, `src/gauntlet/gates.py::diff_text`
and `src/gauntlet/gates.py::added_lines`. In range mode they share one
range, `src/gauntlet/gates.py::_range`: `@{u}...HEAD`, then
`HEAD~1..HEAD`, then the whole tree.

## Diagram

```mermaid
sequenceDiagram
    participant Hook as git hook / user / done
    participant Verdict as verdict.run_verdict
    participant Gates as gates
    participant Rules as rules.load_rule_packs
    participant Git as git
    Hook->>Verdict: stage
    Verdict->>Verdict: load state.json and themis.toml
    loop seven built-in gates
        Verdict->>Gates: gate(root, state, mode)
        Gates->>Git: diff (staged or range)
        Gates-->>Verdict: passed, message
    end
    Note over Gates,Git: project-checks also starts the project's own commands
    Verdict->>Rules: load
    loop each rule
        Verdict->>Gates: evaluate_rule
        Gates-->>Verdict: passed, message
    end
    Verdict-->>Hook: results; exit 1 if a hard one failed
```

## State and data

| Reads / writes | What | Where |
|---|---|---|
| reads | feature phases and approvals | `core/state.json`, in the working tree and, for `phase-order`, in each pushed commit |
| reads | strictness overrides, `[gates]`; commands, `[checks]`; `[verdict]` | `themis.toml` |
| reads | rule packs | `themis/rules/builtin/*.yaml`, `themis/rules/*.yaml` |
| reads | `requires_tests` | `core/memory/constitution.md` |
| reads | documents and flow maps | `specs/`, `toth/` |
| reads | the change | git index and history |

## Side effects

| Category | Effect | Reversible |
|---|---|---|
| process | runs `git` read commands | not applicable: nothing changes |
| process | runs the project's own checks at `prepush` and `ci` | depends on what those commands do |

A failing exit code stops the commit or push that the hook guards.

## Invariants

- The verdict itself writes nothing; a project check may.
- Every gate and rule always reports a line, also when it is `off`.
- Only a failed check whose strictness is `hard` blocks.
- `run_done` relies on `run_verdict` taking only a root and a stage.

## Pitfalls

- **A feature left in `implement` keeps `phase-order` open** for any
  source change: the gate cannot tell which feature a change belongs to.
  Finish features with `gauntlet done`. (Until `gates-that-bite`, any past
  approval kept it open.)
- **Merge commits are not judged** by `phase-order`, so source changed
  only while resolving a conflict is not seen.
- **With no upstream, only the last commit is judged**, however many the
  first push of a branch carries.
- **The checks see the working tree, not the pushed commits**, so an
  uncommitted fix can make a push pass. The message says when the tree is
  dirty.
- **A hook can inherit `GIT_DIR`** (a push from a worktree does). Checks
  run without Git's repository variables for that reason; anything else
  started from a hook needs the same care.
- **`constitution-compliance` runs no test**; it only looks for `test` in
  the changed paths. A broken test reaches a commit and is stopped at the
  push, and only if the project declares its test command.
- A gate message can span several lines. Read results, not output lines,
  as `src/gauntlet/phases.py::run_done` does.
- **`approved-documents` cannot judge older approvals**: one recorded
  before `approved_hash` existed is only counted in the message.
- **`passed: true` in the JSON does not mean checked**: a rule whose
  `kind` has no evaluator has it too. Read `evaluated`, or the `[GUIDE]`
  label in the text report. Until `gates-that-bite` such rules printed
  `PASS`.
- **The range is empty once everything is pushed**, so `done` run after a
  push judges no change.
- **Only `phase-order` reads the state of each commit.** The other gates
  read `core/state.json` from the working tree, also in range mode.
- `commit_message_pattern` reads the latest existing commit, so at
  `precommit` it judges the previous commit's message, not the new one.
- The marker scan of `clarifications-resolved` is literal, so quoting the
  marker anywhere under `specs/` blocks every commit.

## Unknowns

- Whether anything outside this repository parses the `--json` output or
  the `[PASS]` lines; nothing here does.
