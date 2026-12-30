---
module: cli
flow: phase-transitions
covers:
  - "src/gauntlet/cli.py"
  - "src/gauntlet/phases.py"
  - "src/gauntlet/state.py"
  - "src/gauntlet/templates.py"
verified_at: abb89a45da3bd1ba5d6fc8dc860dee5819754ddc
tests:
  - "tests/test_specify.py"
  - "tests/test_specify_from_issue.py"
  - "tests/test_refine_plan.py"
  - "tests/test_cli_refine_plan.py"
  - "tests/test_full_lifecycle.py"
  - "tests/test_repo_sync.py"
  - "tests/test_done.py"
  - "tests/test_timestamps.py"
  - "tests/test_approved_documents.py"
  - "tests/test_approval_record.py"
---
# Flow: Phase transitions, specify to done

## Purpose

Move a feature through `specify → refined → planned → tasks → implement →
done`: each command writes or checks the phase's document under
`specs/<feature-id>/`, records it in `core/state.json`, and the approval
commands mark a document approved and generate the next one. Approval is
always a command the user decides on, never a consequence of generating.

## Entry point

The phase commands of `gauntlet`: `src/gauntlet/cli.py::specify`,
`src/gauntlet/cli.py::refine`, `src/gauntlet/cli.py::refined`,
`src/gauntlet/cli.py::plan`, `src/gauntlet/cli.py::planned`,
`src/gauntlet/cli.py::tasks`, `src/gauntlet/cli.py::approve`,
`src/gauntlet/cli.py::implement` and `src/gauntlet/cli.py::done`; and
`src/gauntlet/cli.py::reapprove`, which changes no phase.

## Steps

Shared by the commands below:

- `refined`, `plan`, `approve` and `implement` first refuse (exit 1) when
  the branch is behind its upstream; a check that cannot run only warns,
  and `--skip-sync-check` skips it —
  `src/gauntlet/cli.py::_require_up_to_date`,
  `src/gauntlet/phases.py::check_repo_up_to_date`.
- Recording a document stores a **new** artifact entry (hash of the
  content, `approved: false`, `generated_at` now), sets the feature's
  `phase` to it, clears `done_at` and saves; a feature new to the state
  also gets `started_at`
  — `src/gauntlet/state.py::ProjectState.record_artifact`.
- Approving reads the document from disk, flips `approved` on the
  recorded entry, sets its `approved_at` and `approved_hash` and saves;
  it changes neither `hash` nor the phase, and a missing document is
  refused — `src/gauntlet/phases.py::run_approve`,
  `src/gauntlet/state.py::ProjectState.approve`,
  `src/gauntlet/state.py::approval_hash`.
- An approval also records git's `user.name` and whether it ran in a
  terminal — `src/gauntlet/phases.py::_approver`,
  `src/gauntlet/cli.py::_approval_via`. With `[approvals]
  require_terminal`, the approving commands first refuse without a
  terminal and ask in one — `src/gauntlet/cli.py::_confirm_approval`.
- `reapprove` does the same for a document already approved, at any
  phase: it renews `approved_hash` and sets `reapproved_at`, leaving
  `approved_at` — `src/gauntlet/phases.py::run_reapprove`.
- Every command that succeeds ends in the
  [issue sync](issue-sync.md) — `src/gauntlet/cli.py::_sync_quietly`.

The normal path:

1. `specify` writes `spec.md` from the template, overwriting any existing
   one, and records `specify` — `src/gauntlet/phases.py::run_specify`,
   `src/gauntlet/templates.py::render_spec`,
   `src/gauntlet/templates.py::write_artifact`. With `--from-issue` it
   refuses when `spec.md` exists or the issue is linked elsewhere, and
   also records the issue link —
   `src/gauntlet/cli.py::_specify_from_issue`,
   `src/gauntlet/phases.py::run_specify_from_issue`.
2. `refine` reads `spec.md`, collects the lines holding the clarification
   marker, and records `refined` **whatever it found**; with markers left
   it lists them and exits 1, without the issue sync —
   `src/gauntlet/phases.py::run_refine`.
3. `refined` runs that same check and recording; if clean, approves
   `refined` and generates the plan (step 4) in the same command —
   `src/gauntlet/cli.py::refined`.
4. `plan` requires `refined` approved
   (`src/gauntlet/state.py::ProjectState.can_start`), then writes the
   `plan.md` skeleton over any existing one and records `planned` —
   `src/gauntlet/phases.py::run_plan`,
   `src/gauntlet/templates.py::render_plan`.
5. `planned` requires only that a `planned` artifact is recorded; it
   approves it and generates the task list (step 6) in the same command —
   `src/gauntlet/cli.py::planned`.
6. `tasks` requires `planned` approved, then writes the `tasks.md`
   skeleton over any existing one and records `tasks` —
   `src/gauntlet/phases.py::run_tasks`,
   `src/gauntlet/templates.py::render_tasks`.
7. `approve` requires only that a `tasks` artifact is recorded; it
   approves it and enters implement (step 8) in the same command —
   `src/gauntlet/cli.py::approve`.
8. `implement` requires `tasks` approved, sets `phase` to `implement` and
   clears `done_at`: no document, no artifact entry —
   `src/gauntlet/phases.py::run_implement`.
9. `done` refuses, listing the reasons and leaving the state untouched,
   unless the phase is `implement`, `tasks.md` exists with no unchecked
   box, and the `ci` verdict passes, which runs the project's own checks; then it sets `phase` to `done` and
   `done_at` to now, and saves — `src/gauntlet/phases.py::run_done`,
   `src/gauntlet/phases.py::unchecked_tasks`,
   `src/gauntlet/verdict.py::run_verdict`. Then it records what the
   feature took, see [time estimate](estimate.md) —
   `src/gauntlet/cli.py::_record_actual_quietly`.

## Diagram

```mermaid
sequenceDiagram
    actor User
    participant Cli as cli (phase command)
    participant Phases as phases.run_*
    participant State as state.ProjectState
    participant Specs as specs/<feature-id>/
    User->>Cli: specify
    Cli->>Phases: run_specify
    Phases->>Specs: write spec.md
    Phases->>State: record_artifact(specify)
    User->>Cli: refined
    Cli->>Phases: run_refine
    Phases->>Specs: read spec.md
    Phases->>State: record_artifact(refined)
    Cli->>State: approve(refined)
    Cli->>Phases: run_plan
    Phases->>Specs: write plan.md
    Phases->>State: record_artifact(planned)
    User->>Cli: planned
    Cli->>State: approve(planned)
    Cli->>Phases: run_tasks
    Phases->>Specs: write tasks.md
    Phases->>State: record_artifact(tasks)
    User->>Cli: approve
    Cli->>State: approve(tasks)
    Cli->>Phases: run_implement
    Phases->>State: phase = implement, save
    User->>Cli: done
    Cli->>Phases: run_done
    Phases->>Specs: read tasks.md
    Phases->>Phases: run_verdict(ci)
    Phases->>State: phase = done, done_at, save
```

```mermaid
flowchart LR
    S[specify] -- refine / refined --> R[refined]
    R -- "refined: clean, approved" --> P[planned]
    R -- markers left: exit 1 --> R
    P -- "planned: approved" --> T[tasks]
    T -- "approve: approved" --> I[implement]
    I -- "done: boxes checked, ci verdict passes" --> D[done]
    D -. "implement (tasks still approved)" .-> I
```

`phase` names the last document **generated**, not the last approved:
after `refined` succeeds it reads `planned`, with `planned` unapproved.

## State and data

| Reads / writes | What | Where |
|---|---|---|
| reads and writes | the feature's `phase`, `started_at`, `done_at` | `core/state.json` |
| reads and writes | per artifact (`specify`, `refined`, `planned`, `tasks`): `hash`, `approved`, `generated_at`, `approved_at`, `approved_hash`, `approved_by`, `approved_via`, `reapproved_at` | `core/state.json` |
| writes | `issue`, on `specify --from-issue` (and in the issue sync) | `core/state.json` |
| writes | `spec.md`, `plan.md`, `tasks.md` skeletons | `specs/<feature-id>/` |
| reads | `spec.md` (`refine`, `refined`), `tasks.md` (`done`) | `specs/<feature-id>/` |
| reads | the order of phases and the command that approves each | `src/gauntlet/state.py::PHASE_ORDER`, `src/gauntlet/state.py::APPROVAL_COMMAND` |

Every time comes from one clock, `src/gauntlet/state.py::utc_now`, and is
optional: a feature recorded before timestamps existed has none, and its
times are only in the git history of `core/state.json`.

## Side effects

| Category | Effect | Reversible |
|---|---|---|
| filesystem | `specify`, `refined`, `plan`, `planned` and `tasks` overwrite their document without asking | only from git, if it was committed |
| state | saves the whole `core/state.json`, one to three times per command | from git |
| network | `git fetch` of the upstream in the up-to-date check | not applicable: it changes only remote-tracking refs |
| filesystem | `done` writes the `actual` block of `specs/<feature-id>/estimate.md` | from git |
| external-service | the issue sync, when on | see [issue sync](issue-sync.md) |

## Invariants

- Generating never approves: a recorded document always starts
  `approved: false`, also when it replaces an approved one.
- `implement` and `done` have no artifact entry.
- A refused `done` leaves `core/state.json` byte-identical.
- `approved_at` is the first approval of a recorded document: the
  [time estimate](estimate.md) measures phases with it, so `reapprove`
  must not move it.
- `plan`, `tasks` and `implement` run only when the previous document is
  approved.
- `started_at` is set once, when the feature enters the state; only a
  feature in phase `done` has a `done_at`.
- A state file without timestamps loads and saves byte-identical.
- A failing issue sync or a failure to record the actual never changes a phase command's exit code.

## Pitfalls

- **`refine` is not read-only.** Run on a feature already further along,
  it moves `phase` back to `refined` and drops that approval (and its
  `approved_at`), while
  `planned` and `tasks` keep theirs; `implement` then goes straight back
  to the implement phase. `specify` on an existing feature does the same
  from the start, and overwrites `spec.md`.
- **`done` can be left.** `implement` checks only that `tasks` is
  approved, so it reopens a `done` feature. This is intended (decided in
  `specs/estimates/spec.md`) and clears `done_at`.
- **`approved_by` and `approved_via` prove nothing**: a program can
  imitate a terminal, and the git name is whatever is configured.
- **`hash` of `planned` and `tasks` is of the skeleton**, taken when it
  was generated. The approved text is `approved_hash`, which an approval
  older than that field does not have.
- **`planned` and `approve` do not look at the document**: a plan or task
  list still full of clarification markers is approved. The
  `clarifications-resolved` gate stops it later, at commit.
- **Order inside one command:** `refined` saves three times (record,
  approve, record the plan), so an error in between leaves the earlier
  steps saved.
- **Stale state objects:** `planned` and `approve` hold a loaded
  `ProjectState`, only to look at it, while `run_approve` and then `run_tasks`/`run_implement` load and save their
  own. Saving the first object after that call would undo the second's
  changes.
- `refine` and `refined` on a feature with no `spec.md` end in a Python
  traceback (`FileNotFoundError`), not a clean message; the exit code is
  still 1.

## Unknowns

- `[phases] require_approval` in `themis.toml` is loaded and saved
  (`src/gauntlet/config.py::GauntletConfig`), but nothing reads it to
  decide anything; whether it is meant to is not stated in the code.
- `core/state.json` is read and rewritten whole with no lock: two
  commands at the same time can lose one's change. How likely that is in
  practice was not tested.
