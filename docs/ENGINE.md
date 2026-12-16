# This harness's CLI: what it needs to implement

`gauntlet`'s own CLI is the actual spec-driven-development engine
this team runs day to day. `scripts/install.sh`/`install.ps1` only
scaffold structure (guardrails, constitution, git hooks) and generate the
`.claude/commands/*.md` wrappers below — they never provide the engine
itself. Each wrapper is prose that tells an agent to run a
`gauntlet` subcommand; if that subcommand doesn't exist yet, the
wrapper (and the git hooks, for `verdict`) will fail with something like
"command not found".

| Generated wrapper              | `gauntlet` subcommand it runs                         |
|---------------------------------|----------------------------------------------------------------|
| `/gauntlet-specify`      | `gauntlet specify <feature-id> "<description>"`         |
| `/gauntlet-refine`       | `gauntlet refine <feature-id>` / `refined <feature-id>` |
| `/gauntlet-plan`         | `gauntlet plan <feature-id>` / `planned <feature-id>`   |
| `/gauntlet-tasks`        | `gauntlet tasks <feature-id>` / `approve <feature-id>`  |
| `/gauntlet-implement`    | `gauntlet implement <feature-id>` / `verdict`           |
| `.git/hooks/pre-commit`/`pre-push` | `gauntlet verdict --stage precommit`/`prepush`        |

## Independence

**This project must never depend on Sanctum as a package or library.**
Sanctum's only contact with this harness is `scripts/install.sh`/
`install.ps1` themselves — generated once (and re-generated on demand) by
Sanctum's `sanctum-deploy` skill, delivered as plain files with no import
or runtime tie back to Sanctum. From the moment those files land here,
this harness is expected to stand on its own: its engine, its
dependencies, its release process, independent of Sanctum's own repo or
package ever being reachable again.

The contract below is everything needed to build that engine without ever
reading Sanctum's source — it's the same behavior `src/sanctum/phases/`
and `src/sanctum/verdict/` implement in Sanctum's own reference build,
written out in full so this harness doesn't need to go look.

## State: `core/state.json`

One JSON file, created on first write, holds the whole lifecycle state:

```json
{
  "charter": {"hash": "<sha256 of constitution.md content>", "approved": true},
  "features": {
    "<feature-id>": {
      "phase": "tasks",
      "artifacts": {
        "specify": {"hash": "<sha256>", "approved": false},
        "refined": {"hash": "<sha256>", "approved": true},
        "planned": {"hash": "<sha256>", "approved": true},
        "tasks":   {"hash": "<sha256>", "approved": false}
      },
      "modules": []
    }
  }
}
```

- `charter` is null until `charter` writes the constitution once.
- Each feature's `artifacts` map has one entry per phase that has been
  *generated* (`specify`, `refined`, `planned`, `tasks`; `implement` never
  gets an artifact entry, only `feature.phase` changes) — `hash` is the
  sha256 of that phase's generated file content, `approved` starts `false`
  and is flipped only by an explicit approval action, never by generation
  itself or by an agent's own judgment.
- `feature.phase` is simply the most recent phase generated for that
  feature (used for display and by the `task-diff-sync` gate below).
- Phase order is fixed: `specify → refined → planned → tasks → implement`.
  Starting phase *P* requires the *previous* phase in that order to have
  `approved: true` — except `specify`, which has no predecessor. Violating
  this must be a hard error (exit 1), not a warning.

## Directory layout this engine reads/writes

```
core/state.json              # above
core/memory/constitution.md  # front matter: requires_tests: bool, version: int
themis.toml                  # see schema below
specs/<feature-id>/
  spec.md                    # written by `specify`
  plan.md                    # written by `plan`
  tasks.md                   # written by `tasks`, standalone (no modules) mode
  tasks/<module>/task-NN.md  # written by `tasks`/`tasks-add`, hub mode only
  cost.md                    # append-only, written by the spec-cost-tracking skill, not this engine
```

## Phase commands

Each command below takes `<feature-id>` (a short slug, e.g. `checkout`)
and an optional `--path` (project root, defaults to `.`). Exit code `0`
on success, `1` on any precondition failure or validation error, with a
clear message on stderr/stdout explaining which precondition failed and
the exact command to run to satisfy it.

### `gauntlet specify <feature-id> "<description>"`

No precondition (always allowed — first phase). Writes
`specs/<feature-id>/spec.md`:

```markdown
# Feature Specification: <feature-id>

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

<description, or "[NEEDS CLARIFICATION: describe this feature]" if omitted>

## User Scenarios

- [NEEDS CLARIFICATION: primary user scenario not yet described]

## Functional Requirements

- [NEEDS CLARIFICATION: functional requirements not yet described]

## Out of Scope

- [NEEDS CLARIFICATION: out-of-scope items not yet described]

## Open Questions

- [NEEDS CLARIFICATION: list open questions here; `gauntlet refine <feature-id>` will refuse to approve while any remain]
```

Then records the `specify` artifact (hash of the file just written,
`approved: false`) in `core/state.json`.

### `gauntlet refine <feature-id>`

No precondition. Reads `specs/<feature-id>/spec.md` (error if missing:
"No spec found ... run specify first"). Scans every line for the literal
substring `[NEEDS CLARIFICATION`. Records the `refined` artifact
regardless of outcome (recording tracks that refinement was *attempted*;
it does not itself approve anything). If any marker lines remain: print
each one and exit `1`. If none remain: print a clean-pass message and
exit `0`. This command never approves — it only checks and records.

### `gauntlet refined <feature-id>`

Runs the exact same check as `refine`. If markers remain: exit `1`,
nothing is approved. If clean: approve the `refined` artifact (requires
one to already be recorded — i.e. `refine`/`refined` must have run at
least once), then immediately generate the plan the same way `plan`
below does. This is refine-check + approve + auto-advance in one step.

### `gauntlet plan <feature-id>`

Precondition: `refined` artifact must be `approved: true` (run `refined`
first). Writes `specs/<feature-id>/plan.md`:

```markdown
# Implementation Plan: <feature-id>

**Depends on:** `specs/<feature-id>/spec.md` (must be refined and approved)

## Approach

[NEEDS CLARIFICATION: describe the technical approach]

## Affected areas

[NEEDS CLARIFICATION: list files/modules this touches]

## Risks

[NEEDS CLARIFICATION: list risks and mitigations]
```

Records the `planned` artifact (`approved: false`).

### `gauntlet planned <feature-id>`

Precondition: a `planned` artifact must already be recorded (i.e. `plan`
ran first) — approving requires something to approve. Approves the
`planned` artifact, then immediately generates the task breakdown the
same way `tasks` below does. This is approve + auto-advance in one step.

### `gauntlet tasks <feature-id>`

Precondition: `planned` artifact must be `approved: true`. Standalone
projects (no modules declared for this feature) write a single
`specs/<feature-id>/tasks.md`:

```markdown
# Tasks: <feature-id>

Generated from `specs/<feature-id>/plan.md`. Check off tasks as you
implement them — `gauntlet verdict` checks these boxes against your diff.

- [ ] [NEEDS CLARIFICATION: break the plan into concrete, checkable tasks]
```

(Hub-mode projects — multiple modules declared via `specify --modules` —
instead write one `specs/<feature-id>/tasks/<module>/task-01.md` per
module, each a placeholder task; further tasks are added with
`tasks-add <feature-id> <module> <slug> "<description>"`, writing
`specs/<feature-id>/tasks/<module>/task-<slug>.md` as
`# Task: <Title>\n\n- [ ] <description>\n`. This mode only matters for
multi-module hub setups — a single-project harness can skip it entirely.)

Records the `tasks` artifact (`approved: false`).

### `gauntlet approve <feature-id>`

Precondition: a `tasks` artifact must already be recorded. Approves the
`tasks` artifact, then immediately marks the feature as entering the
implement phase the same way `implement` below does.

### `gauntlet implement <feature-id>`

Precondition: `tasks` artifact must be `approved: true`. Sets
`feature.phase = "implement"` in state (no file written, no new artifact
entry — this phase has no generated document, just the checked-off task
files themselves).

### `gauntlet verdict [--stage precommit|prepush|ci] [--json]`

No feature argument — evaluates the whole project. Runs, in order:

1. **Five built-in hard gates**, always active:
   - `phase-order`: if source files changed (anything outside `core/`,
     `.git/`, and non-source extensions `.md .toml .lock .json .yaml
     .yml`) but no feature has an approved `tasks` phase, fail.
   - `clarifications-resolved`: fail if any `.md` under `specs/` still
     contains `[NEEDS CLARIFICATION`.
   - `task-diff-sync`: for every feature currently in the `implement`
     phase, fail if source changed but its `tasks.md` (or its modules'
     `task-*.md` files) has no `- [x]` checked box yet.
   - `constitution-compliance`: if `core/memory/constitution.md`'s front
     matter has `requires_tests: true`, fail when source changed but no
     changed file path contains `"test"`.
   - `secret-scan`: fail if any added diff line matches an AWS key
     (`AKIA[0-9A-Z]{16}`), a private-key header, or an
     `api_key`/`secret`/`token`/`password` assignment pattern.
2. **Configurable rule packs** — every `*.yaml` file directly under
   `themis/rules/` (not `themis/rules/builtin/`, and not recursive into
   subdirectories), each with `id`, `description`, `kind`,
   `default_strictness`, `params`. A project-local pack overrides a
   built-in one of the same `id`. Only three `kind` values have an actual
   checker today (anything else is a no-op that always passes):
   - `commit_message_pattern` (`params.pattern`, a regex): fail if the
     latest commit's first line doesn't match.
   - `path_requires_companion` (`params.trigger_globs`,
     `params.companion_glob`): if any changed file matches a trigger
     glob, fail unless some changed file also matches the companion glob.
   - `diff_size_limit` (`params.max_changed_lines`): fail if the diff's
     changed-line count exceeds the limit.

   The other guardrail `kind`s documented in `themis/README.md`
   (`task_scope_limit`, `architecture_and_duplication_check_required`,
   `cross_project_change_requires_handoff`, `sensor_exit_code_required`,
   `handoff_log_required`, `completion_verification_required`) have no
   automated checker yet anywhere in this contract — they stay soft,
   agent-enforced instructions until this engine's `verdict` grows one.

`--stage precommit` diffs the staged index against HEAD; `prepush`/`ci`
diff the range being published (falling back through `@{u}...HEAD` →
`HEAD~1..HEAD` → the full tree). Each gate/rule's `strictness` comes from
`themis.toml`'s `[gates]` table (keyed by gate/rule id), defaulting to
`hard` for the five built-ins and to each rule's own `default_strictness`
otherwise. A gate is *blocking* only when `strictness == "hard"` and it
failed — `soft`/`off` gates still report but never fail the run.

Exit `0` if no gate is blocking, `1` otherwise. With `--json`, emit
`{"results": [{"id", "passed", "strictness", "blocking", "message"}, ...],
"verdict": "pass"|"fail"}`; without it, emit one `[PASS|BLOCK|WARN]
(strictness) id: message` line per gate followed by a `Verdict: PASS` /
`Verdict: FAIL — N hard gate(s) blocking.` summary line.

## `themis.toml`

```toml
[project]
name = "my-harness"
mode = "standalone"        # or "hub" for multi-module projects

[phases]
require_approval = ["specify", "refined", "planned", "tasks"]

[gates]
# gate-or-rule-id = "hard" | "soft" | "off"

[assistants]
enabled = ["claude-code"]

[guardrails]
test_coverage_threshold = 80.0   # advisory only — nothing measures against it automatically
```

Until this engine is built, the generated wrappers and git hooks above
reference subcommands that don't exist yet — that's expected, not a bug
in this script.
