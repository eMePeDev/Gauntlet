# Feature Specification: engine

**Status:** draft
**Created from:** manual specify (`gauntlet specify` doesn't exist yet — this is the feature that builds it)

## Summary

`gauntlet`'s own CLI is currently a placeholder (`src/gauntlet/cli.py` only
has a `version` command). `scripts/install.sh`/`install.ps1` already
generate everything around the engine — guardrails, git hooks, and five
Claude Code command wrappers (`/gauntlet-specify`, `/gauntlet-refine`,
`/gauntlet-plan`, `/gauntlet-tasks`, `/gauntlet-implement`) — but those
wrappers and the `pre-commit`/`pre-push` hooks all invoke `gauntlet`
subcommands that don't exist, so every wrapper and every commit currently
fails with "command not found." This feature implements the engine
natively in `src/gauntlet/`: the phase state machine, the four artifact
phases (specify/refine/plan/tasks) plus implement, and the verdict engine
those hooks and wrappers actually need — built independently rather than
depending on Sanctum as a library, per the explicit choice to implement
natively. **`docs/ENGINE.md` is the authoritative contract** (exact JSON
schema, exact markdown templates, exact gate logic, exact `themis.toml`
schema) — Sanctum wrote it specifically so this harness never has to read
Sanctum's own source; this spec's Functional Requirements summarize it,
but `docs/ENGINE.md` wins on any discrepancy.

## User Scenarios

- An agent runs `/gauntlet-specify checkout "Let users check out with a
  saved card"` — `gauntlet specify checkout "..."` writes
  `specs/checkout/spec.md` from a template, with `NEEDS-CLARIFICATION`
  placeholders for the sections the description didn't cover.
- The agent fills in the spec, then runs `/gauntlet-refine` —
  `gauntlet refine checkout` lists any remaining `NEEDS-CLARIFICATION`
  markers (exit 1) or confirms none remain (exit 0); once clean,
  `gauntlet refined checkout` records the phase approved and writes
  `specs/checkout/plan.md`.
- The agent fills in the plan, runs `/gauntlet-plan` again if needed
  (`gauntlet plan checkout` regenerates the skeleton), then
  `gauntlet planned checkout` approves 'planned' and writes
  `specs/checkout/tasks.md`.
- The agent breaks the plan into checkable tasks in `tasks.md`, then
  `gauntlet approve checkout` approves 'tasks' and moves the feature into
  the `implement` phase.
- The agent implements the checked-off tasks. Every commit is evaluated
  by `gauntlet verdict --stage precommit` (run automatically by
  `.git/hooks/pre-commit`) before it's allowed — per
  `core/memory/constitution.md` principle 4 (v5): verdict runs on every
  commit and push, unconditionally; each gate decides for itself, from
  the diff, whether it has anything to say (most pass trivially with "no
  relevant change" when nothing in their scope changed).
- Someone commits a source change for a feature whose phases were never
  approved in order (e.g. `tasks.md` changed before `planned` was
  approved, or source code changed with no feature specified at all) —
  `gauntlet verdict` blocks with a clear reason naming the missing
  approval.
- Someone commits a change with what looks like a leaked credential in
  it, on a repo with no specs at all — `gauntlet verdict` still catches
  it: `secret-scan` isn't conditioned on any spec-driven state.

## Functional Requirements

- **CLI surface** (`src/gauntlet/cli.py`, replacing the placeholder):
  `specify <feature-id> <description>`, `refine <feature-id>`,
  `refined <feature-id>`, `plan <feature-id>`, `planned <feature-id>`,
  `tasks <feature-id>`, `approve <feature-id>`, `implement <feature-id>`,
  `verdict [--stage precommit|prepush|ci] [--json]`. Every command takes
  `--path` (default `.`) like Sanctum's, for testability.
- **Phase state machine**: `core/state.json` tracks, per feature, which
  phase artifacts exist and which are explicitly approved (approval is a
  deliberate command, never inferred). Phase order:
  `specify -> refined -> planned -> tasks -> implement`. Starting a phase
  whose predecessor isn't approved yet is refused with a message naming
  the exact command to run first.
- **specify**: writes `specs/<feature-id>/spec.md` from a template
  (Summary from the given description, `NEEDS-CLARIFICATION`
  placeholders for User Scenarios / Functional Requirements / Out of
  Scope / Open Questions), records the `specify` artifact.
- **refine / refined**: `refine` scans `spec.md` for
  `NEEDS-CLARIFICATION` and reports remaining markers (exit 1) or a
  clean pass (exit 0); records the `refined` artifact either way (an
  attempt was made, regardless of outcome). `refined` re-checks, refuses
  to approve while markers remain, and on success approves `refined` and
  writes `plan.md`.
- **plan / planned**: `plan` writes `specs/<feature-id>/plan.md` from a
  template (Approach / Affected areas / Risks, each
  `NEEDS-CLARIFICATION` until filled in); requires `refined` approved
  first. `planned` approves `planned` and writes `tasks.md`.
- **tasks / approve**: `tasks` writes `specs/<feature-id>/tasks.md` from a
  template (a single `NEEDS-CLARIFICATION` checklist item to start);
  requires `planned` approved first. `approve` approves `tasks` and
  immediately transitions the feature to the `implement` phase (mirrors
  Sanctum's `approve` = `tasks` approval + auto-`implement`).
- **implement**: marks the feature's phase as `implement` in state.
  Refuses if the feature has never been specified.
- **verdict**: runs unconditionally on every invocation (per
  `core/memory/constitution.md` principle 4, v5) and reports PASS/BLOCK/
  WARN per gate, human-readable by default or `--json`. Exit 1 if any
  gate blocks. Nothing pre-filters which gates run — each gate inspects
  the relevant diff (staged for `precommit`; the push/CI range for
  `prepush`/`ci`) itself and decides whether it has anything to say,
  matching Sanctum's own gate semantics exactly (not a Gauntlet-specific
  simplification):
  - `phase-order`: if no non-doc source file changed, passes trivially
    ("no source changes to check"). If source changed, requires at least
    one specified feature to have an approved `tasks` phase — blocks
    naming `gauntlet specify`/`approve` if not.
  - `clarifications-resolved`: unconditional — scans every tracked spec
    `.md` file for a remaining `NEEDS-CLARIFICATION` marker regardless
    of what this commit touches, and blocks if any exist.
  - `task-diff-sync`: if no non-doc source file changed, passes
    trivially. If source changed, every feature currently in the
    `implement` phase must have at least one checked-off task — blocks
    naming the stalled feature(s) if not.
  - `constitution-compliance`: if `core/memory/constitution.md`'s front
    matter doesn't set `requires_tests: true`, or no non-doc source file
    changed, passes trivially. Otherwise requires at least one changed
    path containing `"test"` — blocks if not.
  - `secret-scan`: unconditional — scans every added line in the diff
    for likely credential patterns, regardless of anything else.
  - Project-authored rule packs (`themis/rules/*.yaml`, loaded alongside
    the synced `themis/rules/builtin/*.yaml`, project files override a
    builtin with the same `id`) are evaluated the same way, dispatched by
    `kind`: `commit_message_pattern`, `path_requires_companion`,
    `diff_size_limit`. `applies_to` is parsed (so a project's `GR-*.yaml`
    files, which already carry it, load without error) but does not
    filter verdict's gate evaluation — it remains guidance for an agent
    reading `themis/` during a phase, per `core/memory/constitution.md`'s
    "Guardrail scoping" section, a separate consumption path from the
    mechanical verdict gates.
  - Gate strictness (`hard` blocks, `soft`/`off` don't) is configurable
    per gate/rule id via `[gates]` in `themis.toml`, defaulting to `hard`
    for the 5 built-ins and each rule's own `default_strictness`
    otherwise.
- **Config** (`themis.toml` at the project root, per `docs/ENGINE.md`'s
  schema; created on demand — installer scaffolding is out of scope, see
  below): `[project] name`/`mode`, `[phases] require_approval`, `[gates]`
  strictness overrides, `[assistants] enabled`, and
  `[guardrails] test_coverage_threshold`. Everything round-trips through
  `load`/`save`; only `[gates]` (via `strictness_for`) and
  `test_coverage_threshold` (advisory data, read but not enforced) are
  actually consulted by this feature — `[project]`, `[phases]`, and
  `[assistants]` are parsed and preserved for schema fidelity with
  `docs/ENGINE.md`, matching Sanctum's own `ThemisConfig` (whose
  `phases.require_approval` isn't wired into its phase-gating logic
  either — that logic is hard-coded in `state.py`'s `can_start`, not
  config-driven).
- **`specs/<feature-id>/cost.md`** is out of scope — append-only, written
  by the `spec-cost-tracking` skill, not this engine (per
  `docs/ENGINE.md`'s directory layout note).

## Out of Scope

- **Hub mode** (`hub register`/`hub list`, `--modules`, per-module task
  breakdowns, hub-linked `specs_root` resolution). Gauntlet is a
  standalone-only harness today; nothing in `docs/ENGINE.md`'s required
  wrapper table needs it.
- **`atlas run` / `atlas status`** (workspace scanning and knowledge-entry
  generation). Referenced by phase-wrapper prose as an instruction to the
  agent, not by any hook or generated command's actual invocation
  contract — a separate feature.
- **`themis add-guardrail` / `add-skill` / `check-greenfield`**
  (Mimir-style entry authoring and the greenfield/brownfield check). This
  is the feature requested in
  `docs/sanctum-feature-request-add-guardrail-command.md` — tracked
  there, not duplicated here.
- **`settlement` / `charter` / `approve-charter` / `ci`**. Scaffolding
  (guardrails, constitution draft, git hooks, command generation) is
  already `scripts/install.sh`/`install.ps1`'s job in this harness, done
  differently (shell heredocs, not a CLI subcommand) — duplicating it as
  a `gauntlet` command isn't needed. `ci` (emitting a GitHub Actions
  workflow) is a small, independent follow-up, not required to unblock
  anything currently broken.
- **`report` / module-scoped implementation status**. Only meaningful in
  hub mode.
- **A coverage-measuring tool.** `test_coverage_threshold` stays advisory
  data in `themis.toml`, exactly as in Sanctum today — no coverage runner
  is wired in.

## Open Questions

- None currently.

## Resolved Decisions

- **Native implementation, no Sanctum dependency** — explicit choice over
  depending on `sanctum-sdd` as a library (see `docs/ENGINE.md`). Logic is
  re-implemented independently in `src/gauntlet/`; matching Sanctum's
  *contract* (CLI args, exit codes, file layout, phase names), not its
  code.
- **Verdict runs on every commit, unconditionally** — `core/memory/
  constitution.md` principle 4 (v5, the original rule, restored after a
  specs/-scoped variant was tried and reverted). No pre-filter decides
  whether gates run; each gate's own logic — faithfully matching
  Sanctum's `verdict/gates.py` — decides whether it has anything to
  flag for a given diff.
- **`applies_to` is agent-facing, not verdict-facing** — it's parsed so
  existing `GR-*.yaml` guardrails load without error, but verdict's gate
  evaluation ignores it; it only matters to an agent consulting
  `themis/rules/` during a specific SDD phase.
- **Config format matches Sanctum's (`themis.toml`)** — no reason to
  diverge; keeps the mental model (and gate-override syntax) identical
  for anyone who's used Sanctum.
- **No Jinja2 dependency** — the five templates involved
  (spec/plan/tasks, each just feature-id/description substitution with
  no loops or conditionals) are simple enough for plain Python string
  formatting; adding a templating engine dependency for this is
  unnecessary. An implementation detail, not a contract change (the
  *rendered output* matches Sanctum's templates).
