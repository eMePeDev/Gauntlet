# Harness bootstrap installer for Windows (PowerShell).
#
# Ensures `uv` is present (installing it via its official installer if not),
# then uses it to install the harness's CLI and wire up PATH. `uv` is a single
# self-contained binary (no Python required to install it) and it can
# download and manage its own Python interpreter, so a bare machine with
# neither Python nor uv on it still works. Node/npm are not a dependency at
# all. PowerShell's Invoke-RestMethod ships with Windows, so there's no
# separate "fetch tool" prerequisite to check here.
#
# Also establishes the harness base directly in this script (guardrails,
# constitution, git hooks, Claude Code commands/skills) — no separate
# "settlement" step and no Python package needs to be installed in the
# harness for any of this.
#
# Usage:
#   powershell -File scripts/install.ps1
#   $env:HARNESS_SOURCE = "<git-url>"; powershell -File scripts/install.ps1

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
# Baked in by Sanctum's `sanctum-deploy` skill for this harness — override
# with the HARNESS_SOURCE/HARNESS_BIN env vars if you need to install from
# somewhere else.
$HarnessSource = if ($env:HARNESS_SOURCE) { $env:HARNESS_SOURCE } else { "https://github.com/eMePeDev/Gauntlet.git" }
$HarnessBin = if ($env:HARNESS_BIN) { $env:HARNESS_BIN } else { "gauntlet" }

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "uv not found - installing it from https://astral.sh/uv ..."
    powershell -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    # uv's installer places the binary under %USERPROFILE%\.local\bin.
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "Could not find 'uv' on PATH after installing it. Open a new terminal (or update PATH yourself) and re-run this script."
    exit 1
}

Write-Host "Installing from: $HarnessSource"
uv tool install --force $HarnessSource
uv tool update-shell

# rtk (https://github.com/rtk-ai/rtk) filters/compresses command output before
# it reaches an AI coding assistant, cutting token usage. It's not a
# dependency of the harness's CLI — best-effort only, never fails this script.
Write-Host ""
Write-Host "Checking for rtk (https://github.com/rtk-ai/rtk) ..."
if (-not (Get-Command rtk -ErrorAction SilentlyContinue)) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        try { winget install rtk-ai.rtk } catch { }
    }
}

if (Get-Command rtk -ErrorAction SilentlyContinue) {
    # --auto-patch is required: plain `rtk init -g` prompts to patch
    # settings.json and defaults to "no" with no TTY attached, silently
    # leaving the actual filtering hook uninstalled.
    try { rtk init -g --auto-patch } catch { }
    Write-Host "rtk is active - restart your AI coding tool (e.g. Claude Code) for the hook to take effect."
} else {
    Write-Warning "Could not install rtk automatically; skipping (not required for the harness CLI itself)."
    Write-Warning "Install it manually from https://github.com/rtk-ai/rtk if you want it."
}

# --- Establishing the harness base ---------------------------------------
# core/, themis/, atlas/, specs/ plus the initial guardrails and
# constitution — compiled directly into this script so none of it depends
# on any CLI being installed. Everything here is create-only: if a file
# already exists (e.g. someone edited or approved it), it's left alone.
Write-Host ""
Write-Host "Establishing the harness base (folders, guardrails, constitution) ..."

New-Item -ItemType Directory -Force -Path "core\memory", "themis", "themis\rules", "atlas", "specs" | Out-Null

# --- One-time migration: guardrail .md naming/location history -------------
# Built-in guardrail prose docs have moved twice: originally unprefixed at
# the root of themis/ (themis\adr-required.md), then GR--prefixed but still
# at the root (themis\GR-adr-required.md), now under themis\rules\
# (themis\rules\GR-adr-required.md) — alongside themis\rules\builtin\ and a
# project-authored guardrail's own paired .yaml+.md, so built-in and
# project-authored guardrails read the same way. A project bootstrapped with
# an older install.ps1 would otherwise keep stale copies at an older location
# forever, since the create-only checks below only ever look for the
# current one. Rename (never overwrite) each .md so any local edits
# survive; the .yaml is always regenerated below anyway, so a stale copy is
# just removed.
foreach ($GuardrailId in @("GR-adr-required", "GR-commit-format", "GR-large-diff-warning",
    "GR-mvp-sized-tasks", "GR-no-quality-drift", "GR-ownership-boundary",
    "GR-sensor-verified-done", "GR-session-handoff", "GR-verify-before-done")) {
    $OldLocMdPath = "themis\$GuardrailId.md"
    $NewLocMdPath = "themis\rules\$GuardrailId.md"
    if ((Test-Path $OldLocMdPath) -and (-not (Test-Path $NewLocMdPath))) {
        Move-Item -Path $OldLocMdPath -Destination $NewLocMdPath
        Write-Host "Migrated $OldLocMdPath -> $NewLocMdPath"
    }
}

foreach ($OldGuardrail in @("adr-required", "commit-format", "large-diff-warning")) {
    $OldMdPath = "themis\$OldGuardrail.md"
    $NewMdPath = "themis\rules\GR-$OldGuardrail.md"
    if ((Test-Path $OldMdPath) -and (-not (Test-Path $NewMdPath))) {
        Move-Item -Path $OldMdPath -Destination $NewMdPath
        Write-Host "Migrated $OldMdPath -> $NewMdPath"
    }
    $OldYamlPath = "themis\rules\builtin\$OldGuardrail.yaml"
    if (Test-Path $OldYamlPath) { Remove-Item -Path $OldYamlPath -Force }
}

$AdrRequired = @'
# Guardrail: ADR required for architecture-sensitive changes

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Changes to architecture-sensitive paths (core logic, guardrail/verdict-style
modules) should include an ADR under `docs/adr/`.

## Rationale

Architecture decisions need a documented trail so future changes don't
blindly break assumptions that were never written down.

## Enforcement

Soft instruction only — no automated check runs this. Flag it when a
relevant change lands without a corresponding ADR.
'@
$AdrRequiredPath = "themis\rules\GR-adr-required.md"
if (-not (Test-Path $AdrRequiredPath)) { Set-Content -Path $AdrRequiredPath -Value $AdrRequired -NoNewline }

$CommitFormat = @'
# Guardrail: Conventional commit messages

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Commit messages should follow Conventional Commits (`type: summary`), e.g.
`feat:`, `fix:`, `docs:`, `style:`, `refactor:`, `test:`, `chore:`,
`perf:`, `build:`, `ci:`.

## Rationale

Consistent commit history makes changelog generation and review easier.

## Enforcement

Soft instruction only — no automated check runs this.
'@
$CommitFormatPath = "themis\rules\GR-commit-format.md"
if (-not (Test-Path $CommitFormatPath)) { Set-Content -Path $CommitFormatPath -Value $CommitFormat -NoNewline }

$LargeDiffWarning = @'
# Guardrail: Flag unusually large diffs

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Warn when a single change touches an unusually large number of lines
(roughly 400+); consider splitting it into smaller, reviewable changes.

## Rationale

Large diffs are harder to review and more likely to hide bugs.

## Enforcement

Soft instruction only — no automated check runs this.
'@
$LargeDiffWarningPath = "themis\rules\GR-large-diff-warning.md"
if (-not (Test-Path $LargeDiffWarningPath)) { Set-Content -Path $LargeDiffWarningPath -Value $LargeDiffWarning -NoNewline }

$MvpSizedTasks = @'
# Guardrail: Tasks must be MVP-sized vertical slices

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Every task in `tasks.md` must be scoped as a small, independently
demonstrable slice of the feature ("MVP-sized"), never a partial layer of
a bigger build. A task should:

- Be completable and verified within a single focused session, without
  depending on a later task just to prove it works.
- Ship something that actually runs on its own — not "half a model" or
  "half a screen" — so if work stops right after it, the repo is left
  working, not mid-collapse.
- Carry its own Definition of Done (how to demonstrate/verify it), not
  just a description of code to write.

## Rationale

Trying to implement an entire feature in one uninterrupted pass ("One
Shot Hero") blows past the context window mid-task, produces
hallucinated or half-finished code, and leaves the next session to
untangle a minefield of changes that don't cohere with anything.
MVP-sized vertical slices turn every task completion into a safe
checkpoint: a session that gets cut short only costs the current task,
never the whole feature.

## Enforcement

Soft instruction only — no automated check runs this yet. Flag it during
the `tasks` phase when an item in `tasks.md`:

- has no stated way to demonstrate or verify it standalone, or
- bundles multiple layers of the feature into a single checkbox (e.g.
  "build the entire backend" or "implement all screens").

Push back and split such tasks before the feature is approved into
`implement`.
'@
$MvpSizedTasksPath = "themis\rules\GR-mvp-sized-tasks.md"
if (-not (Test-Path $MvpSizedTasksPath)) { Set-Content -Path $MvpSizedTasksPath -Value $MvpSizedTasks -NoNewline }

$NoQualityDrift = @'
# Guardrail: No accumulated quality drift

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Before closing a task, its changes must be checked against the project's
architecture rules (constitution, ADRs, established patterns — see
`check-greenfield`) and scanned for logic that already exists
elsewhere in the codebase. Compiling and passing the tests that already
exist is not enough: code can do both while still violating architecture
or duplicating logic that should have been reused.

## Rationale

Quality loss compounds. A session that is otherwise excellent
spec-driven work — clean code, well documented — but bleeds even a small
percentage of quality per feature (say 5%) will, over a system built out
to real scale (the kind of size a million-line codebase reaches), end up
producing something horrible. Each session inherits the last one's drift
and adds its own on top. The harness's core promise is to hold quality
flat across iterations, not just to make any single iteration look good
in isolation.

## Enforcement

Soft instruction only for now — no automated check runs this yet.
Flag it when a task closes and:

- new or changed code isn't checked against the project's stated
  architecture rules, or
- logic was written from scratch where equivalent logic already exists
  elsewhere in the codebase (duplication instead of reuse), or
- the task's own sensors (see `GR-sensor-verified-done`) pass while
  architecture/duplication were never actually checked — a green test
  suite is not proof of architectural conformance.

Once the verdict engine exists, this becomes a required check step
alongside `GR-sensor-verified-done`, not a substitute for it.
'@
$NoQualityDriftPath = "themis\rules\GR-no-quality-drift.md"
if (-not (Test-Path $NoQualityDriftPath)) { Set-Content -Path $NoQualityDriftPath -Value $NoQualityDrift -NoNewline }

$OwnershipBoundary = @'
# Guardrail: Respect module/project ownership boundaries

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Before making a change, check whether it falls within the current
project's own responsibility or belongs to another module or project's
ownership. If it belongs elsewhere — even when technically capable of
making the change directly, with full write access and no blocker in the
way — do not edit it in place. Instead:

1. Identify which module/project actually owns that responsibility.
2. Produce a handoff artifact for it: a document describing what's wrong,
   why it matters, and what needs to change.
3. Stop there. Leave the actual fix to whoever (or whichever session)
   works inside that module/project's own scope.

## Rationale

A harness that manages several related projects only works if each
project's boundaries stay legible — otherwise responsibilities blur, the
same class of fix ends up patched inconsistently in whichever project an
agent happened to be sitting in when it noticed the problem, and it
becomes unclear which project is the source of truth for any given piece
of behavior. This mirrors "Scope discipline" (never change code outside
the current task's scope without authorization), but one level up: the
boundary here is the project/module itself, not just the task within it.

## Enforcement

Soft instruction only — no automated check runs this yet. Flag it when:

- a change is made to a file/module that another known project in the
  same ecosystem owns or sources, instead of producing a handoff for that
  project, or
- an agent reaches across a project boundary "just this once" because it
  had the access to do so, without pausing to check ownership first.
'@
$OwnershipBoundaryPath = "themis\rules\GR-ownership-boundary.md"
if (-not (Test-Path $OwnershipBoundaryPath)) { Set-Content -Path $OwnershipBoundaryPath -Value $OwnershipBoundary -NoNewline }

$SensorVerifiedDone = @'
# Guardrail: Completion must be backed by a sensor's verdict, not the agent's judgment

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

A task or feature must never be marked done based on the agent reading
the code and deciding it looks correct, nor on a shallow, partial probe
(e.g. one `curl` returning `200`). Completion must be backed by actually
executing the project's defined sensors — test runner, linter, type
checker, and any other check the project defines — and reading their
real exit code / pass-fail verdict.

If the project defines a sensor for something (tests, lint, types,
build), that sensor must run at the end of the task and its result is
what decides pass/fail — not the agent's read of the output.

## Rationale

The agent must not be the judge of its own work. Given a large context
and pressure to move on, it will look at code it just wrote and decide
it's "good enough" without running anything — or run one shallow check
(a single successful request) and generalize that into "it works end to
end." Instructions alone ("test this before finishing") don't force
correct behavior, because judgment is still the agent's. Only an
external tool that returns a binary signal — pass or fail, `0` or `1` —
removes that subjectivity. Spec-driven frameworks that only *describe*
what to test without *forcing* the sensors to run at task end will keep
letting broken work through with a green-looking narrative on top.

## Enforcement

Soft instruction only for now — no automated check runs this yet, since
the verdict engine that would invoke sensors and read their exit codes
still needs to be built. Once it exists, this becomes the guardrail's
real job: run the project's defined sensors at the end of every task and
block completion on their exit code. Until then, flag it when:

- a task/feature is declared done without the project's test/lint/type
  commands having actually been executed, or
- "verification" consists only of a manual/shallow probe (a single
  request, a visual glance at output) instead of the project's real
  automated checks.
'@
$SensorVerifiedDonePath = "themis\rules\GR-sensor-verified-done.md"
if (-not (Test-Path $SensorVerifiedDonePath)) { Set-Content -Path $SensorVerifiedDonePath -Value $SensorVerifiedDone -NoNewline }

$SessionHandoff = @'
# Guardrail: Handoff log after every implemented task

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

After each task/chunk is implemented — not only at the end of a session —
update a persistent handoff record for the feature (e.g.
`specs/<feature-id>/progress.md`) with:

- what was just done,
- what broke, was skipped, or is still pending,
- what the current state of the code actually is,
- what the next task/step is expected to be.

Before starting work, a session must read this record first, instead of
reconstructing the state from scratch by re-reading the whole codebase.

## Rationale

Every new session starts with no memory of what came before — like a
shift-work team with no handover. Without a running log, the incoming
session burns a large share of its context just figuring out what
happened, what's done, and what's broken, before it can do anything
useful. Updating the handoff record right after each task (while the
context is still fresh and accurate) instead of waiting for the session
to end makes sure a checkpoint always exists, even if the session gets
cut short mid-task.

## Enforcement

Soft instruction only — no automated check runs this yet, and this is
intentionally **not** tied to commit boundaries — a commit may only land
once at the end of a task, but the handoff record should already reflect
each chunk implemented before that. Flag it when:

- a meaningful chunk of implementation work happens with no corresponding
  update to the feature's handoff record, whether or not that chunk was
  committed yet, or
- a session starts implementation work without first reading the
  existing handoff record for that feature.
'@
$SessionHandoffPath = "themis\rules\GR-session-handoff.md"
if (-not (Test-Path $SessionHandoffPath)) { Set-Content -Path $SessionHandoffPath -Value $SessionHandoff -NoNewline }

$VerifyBeforeDone = @'
# Guardrail: Verify before declaring done

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Never declare a task, feature, or session "done" on impression alone.
Before saying so:

- Re-read the task's Definition of Done (see `GR-mvp-sized-tasks`) and check
  it against what was actually implemented, item by item.
- Run the relevant tests/build/lints and confirm they pass — don't infer
  success from having written the code.
- Confirm every `tasks.md` checkbox claimed as complete matches a real,
  reviewable change, not a partial or stubbed one.

Only check a task's box, or announce a feature as finished, once this
verification has actually happened.

## Rationale

"Premature victory" happens when a session drowns in a large context,
loses track of everything still pending, and calls it done just because
it feels finished. That leaves undone work hidden behind a claimed
success, which is worse than an honest "not done yet" — the next session
trusts the claim and builds on top of gaps it doesn't know exist.

## Enforcement

Soft instruction only — no automated check runs this yet. Flag it when a
task or feature is declared complete without evidence (a test run, a
checklist walkthrough, a demo step) that it was actually verified against
its Definition of Done.
'@
$VerifyBeforeDonePath = "themis\rules\GR-verify-before-done.md"
if (-not (Test-Path $VerifyBeforeDonePath)) { Set-Content -Path $VerifyBeforeDonePath -Value $VerifyBeforeDone -NoNewline }

$ConstitutionPath = "core\memory\constitution.md"
if (-not (Test-Path $ConstitutionPath)) {
    $ProjectName = Split-Path -Leaf (Get-Location)
    $Constitution = @"
---
requires_tests: true
version: 2
---
# $ProjectName Constitution

## Identity

This project is the harness itself — the brain and orchestrator of its
own spec-driven-development process, not a wrapper around another tool.
It is both the harness (governance: guardrails, constitution, process
discipline) and the spec-driven-development kit (the engine that actually
runs ``specify`` -> ``refine`` -> ``plan`` -> ``tasks`` -> ``implement`` -> ``verdict``).
Every guardrail, skill, and command in this project exists to serve its
own lifecycle.

## Principles

1. **Specify before you build.** Every feature ships from an approved spec, plan, and task list before implementation begins.
2. **No unresolved unknowns.** [NEEDS CLARIFICATION] markers must be resolved before a spec can move to planning.
3. **Tests travel with code.** Source changes are expected to ship with matching test changes.
4. **The verdict is binding.** Verdict failures block commits and CI. Gates are adjusted deliberately, never bypassed silently.
5. **Guardrails first.** Always search and use the skills and guardrails present in ``themis/`` before acting — this avoids repeating known bugs, avoids rework, and keeps the code clean and testable.
6. **Atlas is the source of truth.** Atlas must be used as RAG for decision-making when creating, analyzing, and implementing specs.
7. **Scope discipline.** Never change code outside the current task's scope without explicit authorization, and never change code without a task backing it.
8. **Design for the whole team, not just this machine.** Every feature must work for a teammate whose machine may not yet have the required dependencies installed, and for a session that does not yet have this project's enriched context. Never assume a binary, tool, or piece of context is present just because it happens to be available here and now — check for it, or degrade safely, so the same feature doesn't break inconsistently across people and machines.
9. **Independence from Sanctum.** This project's own spec-driven-development engine (``specify``/``refine``/``plan``/``tasks``/``implement``/``verdict``) must be implemented natively, never as a runtime or package dependency on Sanctum. Sanctum's only contact with this project is the ``scripts/install.sh``/``install.ps1`` it generated — see ``docs/ENGINE.md`` for the full contract to implement.

## Guardrail scoping

Guardrails under ``themis/rules/`` may declare an optional ``applies_to`` block so
agents and tooling can filter to the guardrails relevant to what they're
doing, instead of weighing every guardrail unconditionally. Three dimensions
are supported, and this list is closed — adding a fourth requires amending
this section first, so the vocabulary stays small and filterable rather than
free-form:

- ``phase``: one or more of ``specify``, ``refine``, ``plan``, ``tasks``, ``implement``,
  ``testing``, ``commit``.
- ``platform``: one or more target platforms (e.g. ``android``, ``ios``, ``web``,
  ``backend``). Only declared when a guardrail is platform-specific.
- ``language``: one or more source languages (e.g. ``java``, ``kotlin``, ``python``,
  ``typescript``). Only declared when a guardrail is language-specific.

A guardrail that omits ``applies_to``, or omits a dimension within it, applies
unconditionally along that dimension — scoping only ever narrows, so a
guardrail never needs to declare a dimension just to opt in everywhere.

Skills and agents must consume guardrails by matching ``applies_to`` against
their current context (phase, and platform/language when relevant), never
by hardcoding a reference to a specific guardrail id. A skill that names an
individual guardrail goes stale the moment a new guardrail is added for
that phase, since nothing forces the skill to be updated too; querying by
tag means new guardrails apply automatically to every skill running in
that phase, with no coupling between the guardrail set and the skills that
consume it.

## Amendment process

Amendments are made by editing this file directly, then approving the change deliberately (never self-declared by an assistant).
"@
    Set-Content -Path $ConstitutionPath -Value $Constitution -NoNewline
    Write-Host "Drafted core\memory\constitution.md for '$ProjectName' - review before treating it as approved."
}

# --- Builtin guardrail rules (automated, read by the verdict engine) -----
# Unlike the guardrail .md docs above (create-only), these are Sanctum-
# managed and always re-synced, so an updated Sanctum propagates new/
# changed defaults just by re-running this script. Project-authored
# overrides live in themis\rules\*.yaml (one level up) and are never
# touched here. Every builtin guardrail id is prefixed GR- so it reads as
# a guardrail at a glance anywhere it's referenced.
New-Item -ItemType Directory -Force -Path "themis\rules\builtin" | Out-Null

$AdrRequiredRule = @'
id: GR-adr-required
description: "Changes to architecture-sensitive paths should include an ADR under docs/adr/."
kind: path_requires_companion
default_strictness: soft
applies_to:
  phase: [implement]
params:
  trigger_globs:
    - "src/**/verdict/*"
    - "src/**/phases/*"
  companion_glob: "docs/adr/*"
'@
Set-Content -Path "themis\rules\builtin\GR-adr-required.yaml" -Value $AdrRequiredRule -NoNewline

$CommitFormatRule = @'
id: GR-commit-format
description: "Commit messages should follow Conventional Commits (type: summary)."
kind: commit_message_pattern
default_strictness: soft
applies_to:
  phase: [commit]
params:
  pattern: "^(feat|fix|docs|style|refactor|test|chore|perf|build|ci)(\\(.+\\))?: .{1,72}$"
'@
Set-Content -Path "themis\rules\builtin\GR-commit-format.yaml" -Value $CommitFormatRule -NoNewline

$LargeDiffRule = @'
id: GR-large-diff-warning
description: "Warn when a single change touches an unusually large number of lines."
kind: diff_size_limit
default_strictness: soft
applies_to:
  phase: [implement, commit]
params:
  max_changed_lines: 400
'@
Set-Content -Path "themis\rules\builtin\GR-large-diff-warning.yaml" -Value $LargeDiffRule -NoNewline

$MvpSizedTasksRule = @'
id: GR-mvp-sized-tasks
description: "Tasks must be scoped as independently demonstrable, MVP-sized vertical slices, not partial layers of a larger feature."
kind: task_scope_limit
default_strictness: soft
applies_to:
  phase: [tasks]
params:
  require_definition_of_done: true
  max_files_per_task: 8
'@
Set-Content -Path "themis\rules\builtin\GR-mvp-sized-tasks.yaml" -Value $MvpSizedTasksRule -NoNewline

$NoQualityDriftRule = @'
id: GR-no-quality-drift
description: "Each task must be checked against the project's architecture rules and scanned for logic duplication before closing, not just left to compile and pass existing tests."
kind: architecture_and_duplication_check_required
default_strictness: soft
applies_to:
  phase: [implement]
params:
  require_architecture_check: true
  require_duplication_check: true
'@
Set-Content -Path "themis\rules\builtin\GR-no-quality-drift.yaml" -Value $NoQualityDriftRule -NoNewline

$OwnershipBoundaryRule = @'
id: GR-ownership-boundary
description: "Changes that belong to another module/project's ownership must be handed off via a document, not edited in place."
kind: cross_project_change_requires_handoff
default_strictness: soft
params:
  require_handoff_doc: true
  forbid_direct_edit_outside_scope: true
'@
Set-Content -Path "themis\rules\builtin\GR-ownership-boundary.yaml" -Value $OwnershipBoundaryRule -NoNewline

$SensorVerifiedDoneRule = @'
id: GR-sensor-verified-done
description: "Completion must be decided by the project's actual sensors (tests, lint, type checks) returning a pass/fail verdict, never by the agent's own reading of the code or a shallow probe."
kind: sensor_exit_code_required
default_strictness: soft
applies_to:
  phase: [testing]
params:
  require_sensor_exit_code: true
  forbid_self_assessment_as_sole_evidence: true
  forbid_shallow_probe_as_proof: true
'@
Set-Content -Path "themis\rules\builtin\GR-sensor-verified-done.yaml" -Value $SensorVerifiedDoneRule -NoNewline

$SessionHandoffRule = @'
id: GR-session-handoff
description: "A feature's handoff record must be updated after each implemented chunk, independent of commit boundaries, and read before a new session starts work on it."
kind: handoff_log_required
default_strictness: soft
applies_to:
  phase: [implement]
params:
  update_trigger: "per_chunk"
  decoupled_from_commit: true
  required_fields:
    - done
    - broken_or_pending
    - current_state
    - next_step
'@
Set-Content -Path "themis\rules\builtin\GR-session-handoff.yaml" -Value $SessionHandoffRule -NoNewline

$VerifyBeforeDoneRule = @'
id: GR-verify-before-done
description: "A task or feature must not be declared done without verifying it against its Definition of Done (tests run, checklist walked, gaps checked)."
kind: completion_verification_required
default_strictness: soft
applies_to:
  phase: [implement, testing]
params:
  require_test_run: true
  require_checklist_walkthrough: true
'@
Set-Content -Path "themis\rules\builtin\GR-verify-before-done.yaml" -Value $VerifyBeforeDoneRule -NoNewline

Write-Host "Synced builtin guardrails into themis\rules\builtin\"

# themis\README.md documents the schema above (including applies_to) and
# is pure reference material, not project-authored prose — always re-synced
# like the rule YAMLs, never create-only.
$ThemisReadme = @'
# themis/

Guardrails for this harness: standing instructions that steer an agent
(or a human) away from known failure modes during spec-driven development.
Each guardrail exists in two paired files, alongside each other, that
share the same id: `rules/<id>.yaml` — the machine-readable definition
(what it checks, how strict it is by default, when it applies) — and
`rules/<id>.md` — the human-readable version (the guardrail in prose, why
it exists, how it's enforced today). Sanctum's own built-in guardrails
are the one exception: their `.yaml` sits in `rules/builtin/` instead
(always re-synced by `scripts/install.sh`, never hand-edited), while
their `.md` sits in `rules/` alongside every project-authored guardrail's.

Read the `.md` file to understand a guardrail; read the `.yaml` file to
know exactly what an agent or the (future) verdict engine will evaluate.

## The YAML schema

```yaml
id: GR-verify-before-done
description: "One-line summary shown wherever the guardrail is listed."
kind: completion_verification_required   # what checker this maps to
default_strictness: soft                 # soft | hard, once enforcement exists
applies_to:
  phase: [implement, testing]            # optional — see below
params:
  require_test_run: true                 # kind-specific configuration
```

- `id` / `description` / `kind` / `default_strictness` / `params` are
  unchanged from the original schema — `params` is free-form and
  interpreted according to `kind`.
- `applies_to` is the scoping block: it tells an agent or tool *when* a
  guardrail is relevant, so guardrails can be filtered instead of every
  one being weighed unconditionally on every action.

## Guardrail scoping (`applies_to`)

Three dimensions are supported, and the list is closed on purpose — the
full definition and rationale live in `core/memory/constitution.md`
("Guardrail scoping" section), which is the source of truth if this ever
drifts out of sync:

| Dimension  | Meaning                          | Example values                                  |
|------------|-----------------------------------|--------------------------------------------------|
| `phase`    | lifecycle phase it applies during | `specify`, `refine`, `plan`, `tasks`, `implement`, `testing`, `commit` |
| `platform` | target platform, if restricted    | `android`, `ios`, `web`, `backend`                |
| `language` | source language, if restricted    | `java`, `kotlin`, `python`, `typescript`          |

**Omitting a dimension means "applies to all values of it."** Only a
guardrail that needs to *narrow* itself declares a dimension.

## How skills should consume this

A skill (e.g. `__HARNESS_BIN__-tasks`, `__HARNESS_BIN__-implement`) should look up guardrails
by matching its own phase — and platform/language, when it knows them —
against each guardrail's `applies_to`, never by hardcoding "check guardrail
`GR-mvp-sized-tasks`" in its instructions. Tag-based lookup means a guardrail
added later for that phase applies automatically to every skill that runs
in it; a hardcoded reference silently goes stale the moment the guardrail
set changes, since nothing forces every skill that names a guardrail to be
revisited when guardrails are added, removed, or rescoped.

## Current built-in guardrails

Every built-in guardrail's id is prefixed `GR-` so it's recognizable at a
glance anywhere it's referenced (a file listing, a cross-reference in
another guardrail's prose, an agent's own notes).

| id                        | phase(s)             | what it guards                                             |
|---------------------------|-----------------------|--------------------------------------------------------------|
| `GR-adr-required`         | implement              | architecture-sensitive paths get an ADR under `docs/adr/`   |
| `GR-commit-format`        | commit                 | commit messages follow Conventional Commits                 |
| `GR-mvp-sized-tasks`      | tasks                  | tasks are independently demonstrable, MVP-sized slices       |
| `GR-sensor-verified-done` | testing                | "done" is decided by real sensors (tests/lint), not a vibe check |
| `GR-session-handoff`      | implement              | handoff record is updated per chunk, read at session start   |
| `GR-verify-before-done`   | implement, testing     | completion is checked against the Definition of Done         |
| `GR-no-quality-drift`     | implement              | architecture rules and duplication are checked before closing |
| `GR-large-diff-warning`   | implement, commit      | warns on unusually large single changes                      |
| `GR-ownership-boundary`   | (all — no `applies_to`) | changes belonging to another module/project are handed off, not edited in place |

All are `default_strictness: soft` today — advisory, not blocking. An
agent following `core/memory/constitution.md` is the enforcement mechanism
until an automated verdict engine exists.

## Adding a new guardrail

1. Pick an id prefixed `GR-` (e.g. `GR-my-new-rule`) — every built-in
   guardrail's id starts with `GR-` so it reads as a guardrail at a
   glance wherever it's referenced, distinct from a skill, command, or
   plain doc.
2. Write `rules/GR-<name>.yaml` following the schema above, with
   `id: GR-<name>` — not `rules/builtin/`, which is reserved for
   Sanctum's own defaults and gets re-synced on every install. Scope it
   with `applies_to` if it shouldn't apply to every phase, platform, and
   language — omit `applies_to` entirely if it applies unconditionally
   everywhere (see `GR-ownership-boundary` for an example of that).
3. Write the paired `rules/GR-<name>.md` with the guardrail in prose, its
   rationale, and how it's enforced (see any existing file for the
   expected sections: Status, Guardrail, Rationale, Enforcement).
   `sanctum themis add-guardrail` does steps 2-3 for you in one command.
4. If another guardrail's prose needs to reference this one, reference it
   by its full `GR-<name>` id, not a shortened or unprefixed form.
5. If the guardrail needs a new `applies_to` dimension beyond `phase` /
   `platform` / `language`, amend `core/memory/constitution.md` first —
   the vocabulary is deliberately closed.
'@
Set-Content -Path "themis\README.md" -Value $ThemisReadme.Replace("__HARNESS_BIN__", $HarnessBin) -NoNewline
Write-Host "Synced themis\README.md"

# --- Git hooks -------------------------------------------------------------
# Pure generated code, never hand-edited — always (re)written, unlike the
# create-only guardrails/constitution above. Git for Windows runs hooks
# through its bundled sh, so these use the same shebang/content as on
# macOS/Linux.
if (Test-Path ".git") {
    New-Item -ItemType Directory -Force -Path ".git\hooks" | Out-Null

    $PreCommitHook = @"
#!/usr/bin/env sh
# Installed by scripts/install.ps1 — runs the guardrail verdict engine before allowing a commit.
$HarnessBin verdict --stage precommit
"@
    Set-Content -Path ".git\hooks\pre-commit" -Value $PreCommitHook -NoNewline

    $PrePushHook = @"
#!/usr/bin/env sh
# Installed by scripts/install.ps1 — runs the guardrail verdict engine before allowing a push.
$HarnessBin verdict --stage prepush
"@
    Set-Content -Path ".git\hooks\pre-push" -Value $PrePushHook -NoNewline

    Write-Host "Installed git hooks: pre-commit, pre-push"
} else {
    Write-Warning "No .git directory found - skipped git hook install. Run 'git init' first, then re-run this script."
}

# --- Claude Code integration -------------------------------------------
# Slash commands and skills are pure generated code — always (re)written.
# Content uses literal here-strings (@'...'@, no interpolation) so a
# literal "$ARGUMENTS" (a Claude Code template variable, not a PowerShell
# one) survives untouched; __HARNESS_BIN__ is substituted afterward.
New-Item -ItemType Directory -Force -Path ".claude\commands" | Out-Null

function Write-GeneratedCommand {
    param([string]$Name, [string]$Content)
    $Resolved = $Content.Replace("__HARNESS_BIN__", $HarnessBin)
    Set-Content -Path ".claude\commands\$Name.md" -Value $Resolved -NoNewline
}

Write-GeneratedCommand -Name "$HarnessBin-specify" -Content @'
---
description: Create or update the Sanctum spec for a feature.
---
Before drafting, check this project's guardrails (`themis/`, if it has any entries — see `__HARNESS_BIN__ themis add-guardrail`/`add-skill`) for relevant guardrails/decisions, and `atlas status` for any module this feature touches. Then run `__HARNESS_BIN__ specify <feature-id> "$ARGUMENTS"`, then open the generated spec.md and replace every [NEEDS CLARIFICATION] marker you can resolve from the description above. Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
'@

Write-GeneratedCommand -Name "$HarnessBin-refine" -Content @'
---
description: Check a Sanctum spec for unresolved clarifications.
---
Before resolving markers, check this project's guardrails and `atlas status` for anything that settles them (see `__HARNESS_BIN__-specify`). Run `__HARNESS_BIN__ refine <feature-id>`. If it reports remaining markers, resolve them in spec.md and re-run until it passes, then run `__HARNESS_BIN__ refined <feature-id>`. Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
'@

Write-GeneratedCommand -Name "$HarnessBin-plan" -Content @'
---
description: Generate the Sanctum implementation plan for a feature.
---
Before drafting the approach, check this project's guardrails and `atlas status` for the modules this plan touches (see `__HARNESS_BIN__-specify`). Run `__HARNESS_BIN__ plan <feature-id>`, then fill in the generated plan.md and run `__HARNESS_BIN__ planned <feature-id>` once it is ready — this also generates tasks.md (or per-module task placeholders in hub mode) automatically, so proceed straight to breaking it into concrete tasks (see `__HARNESS_BIN__-tasks`). Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
'@

Write-GeneratedCommand -Name "$HarnessBin-tasks" -Content @'
---
description: Generate the Sanctum task list for a feature.
---
`__HARNESS_BIN__ planned <feature-id>` already generated tasks.md — open it, break the plan into concrete, checkable tasks, and run `__HARNESS_BIN__ approve <feature-id>` once it's ready. That also enters the implement phase automatically (see `__HARNESS_BIN__-implement`). Only run `__HARNESS_BIN__ tasks <feature-id>` directly if you need to regenerate the skeleton (e.g. after revising plan.md). Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
'@

Write-GeneratedCommand -Name "$HarnessBin-implement" -Content @'
---
description: Start implementing a Sanctum feature.
---
`__HARNESS_BIN__ approve <feature-id>` already entered the implement phase — no need to run `__HARNESS_BIN__ implement <feature-id>` separately unless state got out of sync. Before implementing each task, run `__HARNESS_BIN__ themis check-greenfield` (greenfield -> clean architecture; brownfield -> validate clean architecture's fit before falling back to the project's established patterns) and check `test_coverage_threshold` in `themis.toml` for what 'adequate test coverage' means here, plus `atlas status` for any module it touches. Implement the checked tasks, checking each `- [ ]` box off in tasks.md as you complete it. `__HARNESS_BIN__ verdict` blocks the commit if source changes and task checkboxes drift apart. Apply the spec-cost-tracking skill around this phase: note the start time (and token/cost figure, best-effort) before running the command above, and append a row to specs/<feature-id>/cost.md after.
'@

Write-GeneratedCommand -Name "atlas-run" -Content @'
---
description: Refresh Atlas's knowledge entries for configured workspaces.
---
Run `atlas run`. For every module it reports as `written`, open that entry's `atlas/<workspace>/<module>/entry.md`, read the module's source at the workspace path in its front matter (and the diff since the last `analyzed_commit`, if this is a refresh rather than a first pass), and replace the body with real documentation, diagrams, and flow/feature maps. Diagrams go in Mermaid syntax, kept clean and focused on the functionality's flow (request -> use case/interactor -> entities/boundaries -> response, following clean architecture) rather than arbitrary code-structure diagrams. Modules reported `skipped-branch` or `skipped-no-registry` need no action here.
'@

Write-Host "Generated Claude Code command adapters under .claude\commands\"

# --- Engine contract doc -----------------------------------------------
# The command adapters above are prose wrappers that tell an agent to run
# <harness_bin> specify/verdict/etc. — they never provide those
# subcommands themselves, and neither does anything else in this script.
# Without this doc, that gap is invisible until someone actually hits a
# "command not found" (e.g. a failing pre-commit hook) with no pointer to
# why or what to do about it. Pure generated reference content — always
# re-synced, like the command adapters.
New-Item -ItemType Directory -Force -Path "docs" | Out-Null
$EngineDoc = @'
# This harness's CLI: what it needs to implement

`__HARNESS_BIN__`'s own CLI is the actual spec-driven-development engine
this team runs day to day. `scripts/install.sh`/`install.ps1` only
scaffold structure (guardrails, constitution, git hooks) and generate the
`.claude/commands/*.md` wrappers below — they never provide the engine
itself. Each wrapper is prose that tells an agent to run a
`__HARNESS_BIN__` subcommand; if that subcommand doesn't exist yet, the
wrapper (and the git hooks, for `verdict`) will fail with something like
"command not found".

| Generated wrapper              | `__HARNESS_BIN__` subcommand it runs                         |
|---------------------------------|----------------------------------------------------------------|
| `/__HARNESS_BIN__-specify`      | `__HARNESS_BIN__ specify <feature-id> "<description>"`         |
| `/__HARNESS_BIN__-refine`       | `__HARNESS_BIN__ refine <feature-id>` / `refined <feature-id>` |
| `/__HARNESS_BIN__-plan`         | `__HARNESS_BIN__ plan <feature-id>` / `planned <feature-id>`   |
| `/__HARNESS_BIN__-tasks`        | `__HARNESS_BIN__ tasks <feature-id>` / `approve <feature-id>`  |
| `/__HARNESS_BIN__-implement`    | `__HARNESS_BIN__ implement <feature-id>` / `verdict`           |
| `.git/hooks/pre-commit`/`pre-push` | `__HARNESS_BIN__ verdict --stage precommit`/`prepush`        |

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
- Phase order is fixed: `specify -> refined -> planned -> tasks -> implement`.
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

### `__HARNESS_BIN__ specify <feature-id> "<description>"`

No precondition (always allowed — first phase). Writes
`specs/<feature-id>/spec.md`:

```markdown
# Feature Specification: <feature-id>

**Status:** draft
**Created from:** `__HARNESS_BIN__ specify`

## Summary

<description, or "[NEEDS CLARIFICATION: describe this feature]" if omitted>

## User Scenarios

- [NEEDS CLARIFICATION: primary user scenario not yet described]

## Functional Requirements

- [NEEDS CLARIFICATION: functional requirements not yet described]

## Out of Scope

- [NEEDS CLARIFICATION: out-of-scope items not yet described]

## Open Questions

- [NEEDS CLARIFICATION: list open questions here; `__HARNESS_BIN__ refine <feature-id>` will refuse to approve while any remain]
```

Then records the `specify` artifact (hash of the file just written,
`approved: false`) in `core/state.json`.

### `__HARNESS_BIN__ refine <feature-id>`

No precondition. Reads `specs/<feature-id>/spec.md` (error if missing:
"No spec found ... run specify first"). Scans every line for the literal
substring `[NEEDS CLARIFICATION`. Records the `refined` artifact
regardless of outcome (recording tracks that refinement was *attempted*;
it does not itself approve anything). If any marker lines remain: print
each one and exit `1`. If none remain: print a clean-pass message and
exit `0`. This command never approves — it only checks and records.

### `__HARNESS_BIN__ refined <feature-id>`

Runs the exact same check as `refine`. If markers remain: exit `1`,
nothing is approved. If clean: approve the `refined` artifact (requires
one to already be recorded — i.e. `refine`/`refined` must have run at
least once), then immediately generate the plan the same way `plan`
below does. This is refine-check + approve + auto-advance in one step.

### `__HARNESS_BIN__ plan <feature-id>`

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

### `__HARNESS_BIN__ planned <feature-id>`

Precondition: a `planned` artifact must already be recorded (i.e. `plan`
ran first) — approving requires something to approve. Approves the
`planned` artifact, then immediately generates the task breakdown the
same way `tasks` below does. This is approve + auto-advance in one step.

### `__HARNESS_BIN__ tasks <feature-id>`

Precondition: `planned` artifact must be `approved: true`. Standalone
projects (no modules declared for this feature) write a single
`specs/<feature-id>/tasks.md`:

```markdown
# Tasks: <feature-id>

Generated from `specs/<feature-id>/plan.md`. Check off tasks as you
implement them — `__HARNESS_BIN__ verdict` checks these boxes against your diff.

- [ ] [NEEDS CLARIFICATION: break the plan into concrete, checkable tasks]
```

(Hub-mode projects — multiple modules declared via `specify --modules` —
instead write one `specs/<feature-id>/tasks/<module>/task-01.md` per
module, each a placeholder task; further tasks are added with
`tasks-add <feature-id> <module> <slug> "<description>"`, writing
`specs/<feature-id>/tasks/<module>/task-<slug>.md` as
`# Task: <Title>` + a blank line + `- [ ] <description>`. This mode only
matters for multi-module hub setups — a single-project harness can skip
it entirely.)

Records the `tasks` artifact (`approved: false`).

### `__HARNESS_BIN__ approve <feature-id>`

Precondition: a `tasks` artifact must already be recorded. Approves the
`tasks` artifact, then immediately marks the feature as entering the
implement phase the same way `implement` below does.

### `__HARNESS_BIN__ implement <feature-id>`

Precondition: `tasks` artifact must be `approved: true`. Sets
`feature.phase = "implement"` in state (no file written, no new artifact
entry — this phase has no generated document, just the checked-off task
files themselves).

### `__HARNESS_BIN__ verdict [--stage precommit|prepush|ci] [--json]`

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
diff the range being published (falling back through `@{u}...HEAD` ->
`HEAD~1..HEAD` -> the full tree). Each gate/rule's `strictness` comes from
`themis.toml`'s `[gates]` table (keyed by gate/rule id), defaulting to
`hard` for the five built-ins and to each rule's own `default_strictness`
otherwise. A gate is *blocking* only when `strictness == "hard"` and it
failed — `soft`/`off` gates still report but never fail the run.

Exit `0` if no gate is blocking, `1` otherwise. With `--json`, emit
`{"results": [{"id", "passed", "strictness", "blocking", "message"}, ...],
"verdict": "pass"|"fail"}`; without it, emit one `[PASS|BLOCK|WARN]
(strictness) id: message` line per gate followed by a `Verdict: PASS` /
`Verdict: FAIL - N hard gate(s) blocking.` summary line.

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
test_coverage_threshold = 80.0   # advisory only -- nothing measures against it automatically
```

Until this engine is built, the generated wrappers and git hooks above
reference subcommands that don't exist yet — that's expected, not a bug
in this script.
'@
Set-Content -Path "docs\ENGINE.md" -Value $EngineDoc.Replace("__HARNESS_BIN__", $HarnessBin) -NoNewline
Write-Host "Synced docs\ENGINE.md"

New-Item -ItemType Directory -Force -Path ".claude\skills\spec-cost-tracking" | Out-Null
$SpecCostSkill = @'
---
name: spec-cost-tracking
description: Record how much wall-clock time and how many tokens each phase of a spec's lifecycle (specify, refine, plan, tasks, implement) consumed, appending to specs/<feature-id>/cost.md. Applied automatically as part of every __HARNESS_BIN__-specify/refine/plan/tasks/implement command in this harness — not meant to be invoked directly.
---

# spec-cost-tracking — cost accounting across a spec's lifecycle

Goal: `specs/<feature-id>/cost.md` ends up with one row per phase the
feature has been through, so the team can see how much time and how many
tokens each phase — and the feature overall — actually cost.

## When this runs

Each `__HARNESS_BIN__-specify`/`__HARNESS_BIN__-refine`/`__HARNESS_BIN__-plan`/`__HARNESS_BIN__-tasks`/
`__HARNESS_BIN__-implement` command wraps its phase with this accounting. It is not
a standalone thing to invoke on its own.

## Before the phase's real work starts

1. Capture the start time: `date -u +%Y-%m-%dT%H:%M:%SZ`.
2. Note the current token/cost figure so a delta can be computed after —
   the exact source depends on what's available in this environment:
   ask the user to run `/cost` and share the number if nothing else works,
   or use the `ccusage` CLI (https://github.com/ryoppippi/ccusage) if it's
   on `PATH` to read it directly from the local session logs, whichever is
   available. If neither is available, skip the token column for this row
   rather than guessing a number.

## After the phase's real work finishes

1. Capture the end time the same way.
2. Get the token/cost figure again the same way as before, and compute the
   delta.
3. Append one row to `specs/<feature-id>/cost.md` (create the file with a
   header row if it doesn't exist yet):

   ```
   | Phase | Started | Finished | Duration | Tokens |
   |---|---|---|---|---|
   | specify | 2026-01-01T10:00:00Z | 2026-01-01T10:15:00Z | 15m | ~12k |
   ```

   Duration is the human-readable difference between start and end;
   Tokens is the delta from step 2, or `—` if it couldn't be determined.

## Notes

- Never block or fail the phase's actual work over a missing token
  figure — accounting is best-effort, the phase's real command is not.
- If `specs/<feature-id>/cost.md` doesn't exist yet, this is the first
  phase recorded for that feature — create it, don't treat that as an
  error.
'@
Set-Content -Path ".claude\skills\spec-cost-tracking\SKILL.md" -Value $SpecCostSkill.Replace("__HARNESS_BIN__", $HarnessBin) -NoNewline

New-Item -ItemType Directory -Force -Path ".claude\skills\harness-bootstrap" | Out-Null
$HarnessBootstrapSkill = @'
---
name: harness-bootstrap
description: Get this harness working on a fresh machine — install its CLI and fully wire up guardrails, hooks, and Claude Code commands, with zero outside context needed. Use whenever the harness's CLI isn't found, right after cloning this repo, or when the user says "configura esse projeto", "instala as dependências", "esse repo não está rodando", "bootstrap this repo", or similar.
user-invocable: true
---

# harness-bootstrap — get this repo working from a cold clone

Goal: whoever (human or AI) just cloned this repo, with no prior context
about it, ends up with its CLI installed, `core/`, `themis/`, `atlas/`,
`specs/` in place, guardrails synced, git hooks enforcing verdict, and
`.claude/commands/` ready to use. Everything needed for this lives in this
repo already — `scripts/install.sh`/`install.ps1` are self-contained (their
default source and binary name are baked in) and do the entire job in one
run; there is no separate "settlement" step to remember.

## Step 1 — is the CLI already available?

Try the binary name this repo's `README.md` or `.claude/commands/*.md`
reference (look at any `.claude/commands/*.md` file — its body shows the
actual command, and its filename prefix is that same binary name, e.g.
`gauntlet-specify.md`). Run `command -v <that-binary>`
(macOS/Linux/WSL/Git Bash) or
`Get-Command <that-binary> -ErrorAction SilentlyContinue` (PowerShell). If
it resolves AND `.git/hooks/pre-commit` already exists, the repo is
already fully set up — skip to Step 3.

## Step 2 — run this repo's own installer

Don't hand-roll install commands — this repo already carries what it
needs, generated for it specifically:

- **macOS/Linux** (`uname -s` responds `Darwin`/`Linux`, including WSL/Git
  Bash on Windows): `sh scripts/install.sh`
- **Native Windows** (PowerShell/cmd; no `uname`):
  `powershell -ExecutionPolicy ByPass -File scripts\install.ps1`

Tell the user before running it — it installs `uv` if missing (fetching a
remote installer) and best-effort installs `rtk`. If it fails because the
CLI's source isn't reachable yet (e.g. a private repo the user isn't
authenticated against, or the source project hasn't published an
installable package yet), report that plainly rather than retrying
blindly — this is an environment/access problem, not something to route
around.

This single run installs the CLI, syncs guardrails, installs git hooks,
and (re)generates `.claude/commands/`. It's idempotent: safe to re-run any
time, since it only refreshes generated content and never touches an
already-edited constitution or project-authored guardrail overrides.

It does not implement this repo's own CLI subcommands
(`specify`/`refine`/`plan`/`tasks`/`implement`/`verdict`) — read
`docs/ENGINE.md` (generated alongside everything above) and implement
that contract natively in this repo. Never add Sanctum itself as a
dependency to satisfy it.

PATH may not be visible to the *current* shell right away — resolve the
installed binary directly (`~/.local/bin` on macOS/Linux,
`%USERPROFILE%\.local\bin` on Windows) or open a new terminal.

## Step 3 — report

Say plainly what was already there vs. what this just set up, and that
the CLI is ready to use.

## Notes

- Never assume a specific CLI binary name — read it from what's already
  in this repo (`.claude/commands/`), since it's aliased per-harness.
- If `.git` doesn't exist, ask before running `git init` — the installer's
  git-hook step needs it, but creating a repo isn't this skill's call to
  make silently.
'@
Set-Content -Path ".claude\skills\harness-bootstrap\SKILL.md" -Value $HarnessBootstrapSkill -NoNewline

Write-Host "Copied Claude Code skills into .claude\skills\"

# --- rtk SessionStart hook -------------------------------------------------
# Best-effort JSON merge into .claude\settings.json — never fails the
# script and never corrupts an existing file: any error here is caught and
# only produces a warning, and the write is atomic (temp file + move).
New-Item -ItemType Directory -Force -Path ".claude" | Out-Null
$SettingsPath = ".claude\settings.json"
try {
    if ((Test-Path $SettingsPath) -and (Get-Content -Path $SettingsPath -Raw).Trim()) {
        $Settings = Get-Content -Path $SettingsPath -Raw | ConvertFrom-Json
    } else {
        $Settings = [PSCustomObject]@{}
    }

    if (-not ($Settings.PSObject.Properties.Name -contains "hooks")) {
        $Settings | Add-Member -MemberType NoteProperty -Name "hooks" -Value ([PSCustomObject]@{})
    }
    if (-not ($Settings.hooks.PSObject.Properties.Name -contains "SessionStart")) {
        $Settings.hooks | Add-Member -MemberType NoteProperty -Name "SessionStart" -Value @()
    }

    $RtkCommand = "(command -v rtk >/dev/null 2>&1 && rtk init -g --auto-patch >/dev/null 2>&1) || true"
    $AlreadyPresent = $false
    foreach ($Entry in @($Settings.hooks.SessionStart)) {
        foreach ($Hook in @($Entry.hooks)) {
            if ($Hook.type -eq "command" -and $Hook.command -eq $RtkCommand) { $AlreadyPresent = $true }
        }
    }

    if (-not $AlreadyPresent) {
        $NewEntry = [PSCustomObject]@{
            hooks = @(
                [PSCustomObject]@{ type = "command"; command = $RtkCommand; statusMessage = "Ensuring rtk is active..." }
            )
        }
        $Settings.hooks.SessionStart = @($Settings.hooks.SessionStart) + $NewEntry
    }

    $TmpPath = "$SettingsPath.tmp"
    ($Settings | ConvertTo-Json -Depth 10) | Set-Content -Path $TmpPath
    Move-Item -Path $TmpPath -Destination $SettingsPath -Force
    Write-Host "Wired the rtk keep-alive hook into .claude\settings.json"
} catch {
    Write-Warning "Could not update .claude\settings.json for the rtk session hook (left untouched, not required)."
}

Write-Host ""
Write-Host "Done. Open a new terminal (so the updated PATH takes effect) to use the installed CLI."
