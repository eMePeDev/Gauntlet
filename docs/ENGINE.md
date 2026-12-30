# This harness's CLI: what it needs to implement

`gauntlet`'s own CLI is the actual spec-driven-development engine
this team runs day to day, and `gauntlet init` (below) sets a project up
for it: guardrails, constitution, `themis.toml`, git hooks and the
`.claude/commands/*.md` wrappers below. Each wrapper is prose that tells
an agent to run a `gauntlet` subcommand.

This document is Gauntlet's own contract, maintained by hand in this
repository; change it in the same commit as the behaviour it describes.

| Wrapper (from `gauntlet init`) | `gauntlet` subcommand it runs                         |
|---------------------------------|----------------------------------------------------------------|
| `/gauntlet-specify`      | `gauntlet specify <feature-id> "<description>"` / `--from-issue <ref>` |
| `/gauntlet-refine`       | `gauntlet refine <feature-id>` / `refined <feature-id>` |
| `/gauntlet-plan`         | `gauntlet plan <feature-id>` / `planned <feature-id>`   |
| `/gauntlet-tasks`        | `gauntlet tasks <feature-id>` / `approve <feature-id>`  |
| `/gauntlet-implement`    | `gauntlet implement` / `sync` / `done <feature-id>`, `verdict` |
| `.git/hooks/pre-commit`/`pre-push` | `gauntlet verdict --stage precommit`/`prepush`        |

## Independence

**This project must never depend on Sanctum as a package or library.**
Sanctum seeded this harness once (its `sanctum-deploy` skill generated the
first install scripts and this document); since then Gauntlet owns its
engine, its scaffolding and this contract. Improvements to Sanctum's
defaults reach Gauntlet only as ordinary, reviewed changes made here, never
as a regeneration that overwrites files.

The contract below is everything needed to build the engine without ever
reading Sanctum's source.

## State: `core/state.json`

One JSON file, created on first write, holds the whole lifecycle state:

```json
{
  "charter": {"hash": "<sha256 of constitution.md content>", "approved": true},
  "features": {
    "<feature-id>": {
      "phase": "tasks",
      "artifacts": {
        "specify": {"hash": "<sha256>", "approved": false, "generated_at": "2026-12-20T14:03:11Z"},
        "refined": {"hash": "<sha256>", "approved": true, "generated_at": "<time>", "approved_at": "<time>", "approved_hash": "<sha256>"},
        "planned": {"hash": "<sha256>", "approved": true, "generated_at": "<time>", "approved_at": "<time>"},
        "tasks":   {"hash": "<sha256>", "approved": false, "generated_at": "<time>"}
      },
      "modules": [],
      "issue": {"repo": "<owner>/<name>", "number": 12},
      "started_at": "2026-12-20T14:03:11Z"
    }
  }
}
```

- `charter` is null until `charter` writes the constitution once.
- Each feature's `artifacts` map has one entry per phase that has been
  *generated* (`specify`, `refined`, `planned`, `tasks`; `implement` and
  `done` never get an artifact entry, only `feature.phase` changes) — `hash` is the
  sha256 of that phase's content when it was recorded, so for `planned`
  and `tasks` that of the generated skeleton; `approved` starts `false`
  and is flipped only by an explicit approval action, never by generation
  itself or by an agent's own judgment.
- `approved_hash` is the sha256 of the document as it was approved (for
  `tasks`, with every `- [x]` read as `- [ ]`, so checking a task off
  changes nothing). It is written by every approval; an approval older
  than the field has none. `reapproved_at` is the time of the last
  `gauntlet reapprove`; `approved_at` keeps the first one, because it
  marks when the phase ended.
- `approved_by` is git's `user.name` on the machine that approved, left
  out when unset; the e-mail is never recorded, because this file may be
  public. `approved_via` is `terminal` when the command ran in an
  interactive terminal, else `non-interactive` (an agent or a script).
  `reapprove` replaces both. This is a record, **not proof of identity**:
  a program can imitate a terminal, set any git name or edit this file.
- `feature.phase` is simply the most recent phase generated for that
  feature (used for display and by the `task-diff-sync` gate below).
- `issue` is optional: the GitHub issue linked to the feature (see
  `gauntlet link`/`sync`). Absent means not linked, and it is written only
  when set, so unlinked features serialise exactly as before. The
  repository is stored per feature, so features can point at issues in
  different repositories. One issue is linked to at most one feature.
- Timestamps are UTC ISO-8601 to the second (`2026-12-20T14:03:11Z`).
  Per artifact: `generated_at`, when it was recorded, and `approved_at`,
  when it was approved; recording it again replaces both, so a dropped
  approval drops its time. Per feature: `started_at`, when it first
  entered the state (its first `specify`; running `specify` again never
  moves it), and `done_at`, when `done` succeeded, removed when the
  feature leaves `done`. All are optional and written only when set:
  features recorded before they existed load and save unchanged, and
  simply have no such times.
- Phase order is fixed: `specify → refined → planned → tasks → implement
  → done`. Starting phase *P* requires the *previous* phase in that order
  to have `approved: true` — except `specify`, which has no predecessor,
  and `done`, whose precondition is `feature.phase == "implement"` (see
  `gauntlet done`). Violating this must be a hard error (exit 1), not a
  warning. `done` is the last phase, but not locked: `implement` (its
  `tasks` are still approved) or recording a document again reopens the
  feature and clears `done_at`.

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
  estimate.md                # tags, size and key points by the agent; estimates and actual by `estimate`
  cost.md                    # append-only, written by the spec-cost-tracking skill, not this engine
toth/                        # the Toth knowledge base: see `gauntlet toth` below
  README.md                  # index block rewritten by `gauntlet toth index`
  <module>/README.md         # the module's overview
  <module>/<flow>.md         # one mapped flow
```

`gauntlet init` also writes `themis/`, `.claude/` and the git hooks; see
below.

## `gauntlet init [--path <root>] [--name <project>] [--force] [--no-deps]`

Sets a project up from the scaffold shipped inside the installed package
(`src/gauntlet/scaffold/`). Safe to re-run at any time; it is also how a
project picks up a newer release's managed files.

Every scaffold file belongs to one ownership class, given by the scaffold
directory it lives in:

| Class | Files | Behaviour |
|---|---|---|
| user-owned (`scaffold/user/`) | `core/memory/constitution.md`, `themis.toml`, `themis/rules/GR-*.md`, `docs/architecture.md`, `toth/README.md`, `toth/glossary.md` | written only when absent; an existing file is never changed |
| managed (`scaffold/managed/`) | `themis/README.md`, `themis/rules/builtin/GR-*.yaml`, `.claude/commands/gauntlet-*.md`, `.claude/skills/*/SKILL.md`, git hooks | always brought to this release's content |
| never touched | `core/state.json`, everything under `specs/`, project guardrails `themis/rules/GR-*.yaml` | not read or written by `init` (`specs/` is created when absent) |

The managed `.claude/skills/` are: `spec-cost-tracking` (cost rows per
phase), `harness-bootstrap` (setting a machine and project up) and
`task-loop` (one task of a feature in `implement`, from the handoff record
to its single commit) and `verdict-triage` (each gate's trigger, how to
locate it and the fix that keeps it meaningful, for a blocked commit or
push) and `add-guardrail` (a project guardrail's paired files, with
`applies_to` checked against the constitution) and `public-push-check`
(read-only scan of what a push or an issue sync would publish) and
`architecture-review` (the plan's "Architecture fit" and each task's
imports, placement and duplication checked against
`docs/architecture.md`) and `toth` (consult the `toth/` flows a spec,
plan, task list or code change touches, mapping missing ones first from
the code; ships `templates/flow.md` and `templates/module.md`, which hold
no clarification marker) and `estimate` (a feature's tags, size and
estimate after its spec and its task list, its key points after `done`). Every scaffold skill opens with front matter whose
`name` equals its folder and has a non-empty `description`, and selects
guardrails by `applies_to`, never by naming a `GR-` id.

Scaffold paths mirror the project, except that a segment starting with
`dot-` maps to `.` (`dot-claude/` → `.claude/`). `__PROJECT_NAME__` in
user-owned files becomes `--name` (default: the root folder's name).
Files are written byte-exact and only when their content differs.

`.claude/settings.json` is merged, not replaced, read once and written at
most once (temp file + rename), with one report line:

- the rtk `SessionStart` hook is appended when absent;
- each Claude Code plugin selected by `[claude] plugins` (default: all
  three below) gets `extraKnownMarketplaces.<marketplace> = {"source":
  {"source": "github", "repo": <repo>, "ref": <pin>}}` and
  `enabledPlugins["<plugin>@<marketplace>"] = true`, each only when
  absent. An existing `enabledPlugins` value, `false` included, is never
  changed. A marketplace entry already pointing at the same `github`
  repository at another `ref` is moved to the pin below — the one existing
  value `init` changes; an entry pointing anywhere else is the project's
  own and is left alone, with a warning. `init` never deletes an entry.
- A file that is not a JSON object, or whose `hooks`,
  `extraKnownMarketplaces` or `enabledPlugins` is not an object (or whose
  `hooks.SessionStart` is malformed), is left byte-identical, with a
  warning. An unknown id in `[claude] plugins` is skipped with a warning;
  an unreadable `themis.toml` or a `[claude] plugins` that is not a list
  of ids declares no plugin, with a warning.

| Plugin | Repository | Marketplace | Pin (`ref`) |
|---|---|---|---|
| `cartographer` | `kingbootoshi/cartographer` | `cartographer-marketplace` | `a62d16981b6aa1f5f6ef56701c49b81a16a8e30a` |
| `claude-mem` | `thedotmack/claude-mem` | `thedotmack` | `v17.13.0` |
| `headroom` | `headroomlabs-ai/headroom` | `headroom-marketplace` | `v0.46.0` |

Pins are tags where the repository publishes them, otherwise a full commit
SHA (cartographer has no tags). A SHA `ref` needs Claude Code 2.1.324 or
later. Claude Code honours these entries only once the folder's trust
dialog is accepted, and declaring a plugin does not install it.
A new upstream version reaches adopters only when Gauntlet bumps a pin
here and in `src/gauntlet/plugins.py`.

**Dependencies.** Unless `--no-deps` is given, after the settings merge
and before the git hooks, `init` installs what the selected plugins need,
each only when missing and never with `sudo`:

| Dependency | When | Install command |
|---|---|---|
| each selected plugin | `claude` on PATH and the plugin not in `claude plugin list --json` | `claude plugin marketplace add <repo>@<pin> --scope project` when `claude plugin marketplace list --json` does not show the marketplace at its pin (followed by `claude plugin marketplace update <marketplace>` when it showed another `ref`), then `claude plugin install <plugin>@<marketplace> --scope project`, both run in the project root |
| `node` ≥ 20.12 | claude-mem selected | `brew install node` when Homebrew is on PATH; otherwise nvm's `v0.42.0` install script then `nvm install --lts`; on Windows `winget install -e --id OpenJS.NodeJS.LTS` |
| `bun` ≥ 1.2.16 | claude-mem selected | `curl -fsSL https://bun.sh/install \| bash`; on Windows `powershell -c "irm bun.sh/install.ps1 \| iex"` |
| `headroom` CLI | headroom selected | `uv tool install --python 3.13 "headroom-ai[all]==0.46.0"` (the plugin's pinned version) |

Plugins come first, then runtimes in the order above. Each gets one line:
`present` (nothing run), `installed`, `outdated` (an older `node`/`bun`,
reported with a warning and never upgraded or replaced), `failed` (a
warning naming the manual command; a command is given at most 600 s) or
`manual` (no `claude` on PATH: the install command is printed as a note).
Declaring a marketplace in settings does not register it with the
`claude` CLI, and declaring a plugin does not install it, which is why
`init` runs `marketplace add` (it writes the same entry the merge wrote)
and `plugin install`. With cartographer selected and `claude --version`
older than 2.1.324, `init` warns that cartographer will not load until
Claude Code is updated. With headroom selected, `init` notes that `headroom
wrap claude` — which routes Claude Code through Headroom's local proxy —
is each person's own step; `init` never runs it. None of this changes the
exit code.

**Git hooks** (`pre-commit`, `pre-push`, marked `# Managed by gauntlet
init`) are written last, into the directory git runs hooks from (`git
rev-parse --git-path hooks`: `.git/hooks`, or `core.hooksPath`, shared by
worktrees), with mode 0755 on POSIX. An existing hook carrying the marker
or a legacy `# Installed by scripts/install.sh`/`install.ps1` header is
refreshed. Any other existing hook makes `init` touch neither hook and
fail, naming the file and `gauntlet init --force`; `--force` replaces it.
When the root is not a git repository, or is a folder below the
repository's root, hooks are skipped with a warning.

Output: one `warning: …` line per warning, then one `<status> <path>` line
per file (`created`, `refreshed`, `unchanged`, `kept`), then one `<status>
<dependency>` line per dependency, then `note: …` lines, then `error: …`
lines, then — when dependencies ran — `Dependencies: N present, N
installed, N outdated, N failed, N manual`, and last `Init: N created, N
refreshed, N unchanged, N kept`. Run
inside a Gauntlet checkout whose source is not the installed package,
`init` warns first, since managed files would be refreshed to the
installed release. **Exit code:** `1` when a foreign hook was refused,
`0` otherwise (warnings included).

## Phase commands

Each command below takes `<feature-id>` (a short slug, e.g. `checkout`)
and an optional `--path` (project root, defaults to `.`). Exit code `0`
on success, `1` on any precondition failure or validation error, with a
clear message on stderr/stdout explaining which precondition failed and
the exact command to run to satisfy it.

**Repository up-to-date check.** `refined`, `plan`, `approve` and
`implement` — the commands that start planning or code work — first
check the git repository at the project root, before any other
precondition, and take `--skip-sync-check` to skip it:

1. not inside a git work tree → skipped, `not a git repository`;
2. the current branch has no upstream (`@{u}`) → skipped, `branch <b>
   has no upstream`;
3. `git fetch --quiet` (with `GIT_TERMINAL_PROMPT=0`, `GIT_SSH_COMMAND`
   defaulting to `ssh -o BatchMode=yes`, and a 30-second timeout, so it
   never waits for a password or hangs) fails → skipped, `could not
   fetch <upstream>`;
4. `git rev-list --count HEAD..@{u}` > 0 → **behind**: prints `<branch>
   is <n> commit(s) behind <upstream>: update it first (e.g. `git
   pull`), or pass --skip-sync-check.` and exits `1`; nothing is written,
   recorded or synced;
5. otherwise (equal, or only ahead) → continues silently.

A skipped check prints `warning: repository up-to-date check skipped:
<reason>` on stderr and continues; `--skip-sync-check` prints `warning:
repository up-to-date check skipped (--skip-sync-check)`. Uncommitted
changes never block: the lifecycle leaves `spec.md` and `plan.md`
uncommitted between phases.

**Approvals from a terminal only.** With `[approvals] require_terminal =
true` in `themis.toml`, the approving commands (`refined`, `planned`,
`approve`, `reapprove`) begin by checking that their input and output are
a terminal. If not, they exit `1` saying that the user has to run them.
If so, they ask `Approve <what>? [y/N]`, and anything but yes exits `1`.
Either way nothing was written yet. It is off by default, because it also
stops an agent from running the command after the user approved in chat.
It guards against accidental approvals, not against a program that
imitates a terminal.

### `gauntlet specify <feature-id> "<description>" [--repo <owner>/<name>]`

No precondition (always allowed — first phase). `--repo` only chooses
where the feature's issue is created (see "Automatic issue sync"). Writes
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

#### `gauntlet specify <feature-id> --from-issue <ref>`

Starts a spec from an existing GitHub issue (`<ref>` as for `gauntlet
link`). Takes neither a description nor `--repo`. Exits 1, writing
nothing, when the ref does not resolve, `specs/<feature-id>/spec.md`
already exists (importing never overwrites a spec), the issue is linked
to another feature, or it cannot be read. Reading is allowed with
`[github] issues = false`, since the user named the issue. Otherwise it
writes:

```markdown
# Feature Specification: <feature-id>

**Status:** draft
**Created from:** `gauntlet specify --from-issue <owner>/<name>#<n>`

## Summary

<issue title>

Imported from <owner>/<name>#<n>.

## User Scenarios
… (the four sections above, each with its clarification marker) …

## Source issue

> <the issue body, every line prefixed with "> ">
```

The quote keeps the issue's own headings and checkboxes from reading as
spec sections or tasks. It then records the `specify` artifact and the
`issue` link, and — with the opt-in on — reconciles the issue, which
appends the Gauntlet block below the issue's existing text.

### `gauntlet refine <feature-id>`

No precondition. Reads `specs/<feature-id>/spec.md` (error if missing:
"No spec found ... run specify first"). Scans every line for the literal
substring `[NEEDS CLARIFICATION`. Records the `refined` artifact
regardless of outcome (recording tracks that refinement was *attempted*;
it does not itself approve anything). If any marker lines remain: print
each one and exit `1`. If none remain: print a clean-pass message and
exit `0`. This command never approves — it only checks and records.

### `gauntlet refined <feature-id> [--skip-sync-check]`

Runs the exact same check as `refine`. If markers remain: exit `1`,
nothing is approved. Like `planned` and `approve`, it approves the
document as it is on disk at that moment, and exits `1` when there is
none. If clean: approve the `refined` artifact (requires
one to already be recorded — i.e. `refine`/`refined` must have run at
least once), then immediately generate the plan the same way `plan`
below does. This is refine-check + approve + auto-advance in one step.

### `gauntlet plan <feature-id> [--skip-sync-check]`

Precondition: `refined` artifact must be `approved: true` (run `refined`
first). Writes `specs/<feature-id>/plan.md`:

```markdown
# Implementation Plan: <feature-id>

**Depends on:** `specs/<feature-id>/spec.md` (must be refined and approved)

## Approach

[NEEDS CLARIFICATION: describe the technical approach]

## Architecture fit

[NEEDS CLARIFICATION: which layer of docs/architecture.md each new or changed module belongs to, the dependencies it adds, and any exception]

## Flows affected

[NEEDS CLARIFICATION: the toth/ flow documents this change reads, maps or changes; "not mapped yet" for a flow with no document, which gets a mapping task before any task that changes it; "none" when no existing flow is touched]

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

### `gauntlet approve <feature-id> [--skip-sync-check]`

Precondition: a `tasks` artifact must already be recorded. Approves the
`tasks` artifact, then immediately marks the feature as entering the
implement phase the same way `implement` below does.

### `gauntlet reapprove <feature-id> <spec|plan|tasks>`

Approves the current text of a document that was already approved and has
changed since, so that `approved-documents` passes again. Like every
approval it is the user's decision, never an agent's. It renews
`approved_hash`, sets `reapproved_at` and syncs the issue; the feature
stays in its phase and no document is written. Exits `1`, recording
nothing, when the name is not one of the three, the document was never
approved, does not exist, or still holds a clarification marker.

### `gauntlet implement <feature-id> [--skip-sync-check]`

Precondition: `tasks` artifact must be `approved: true`. Sets
`feature.phase = "implement"` in state (no file written, no new artifact
entry — this phase has no generated document, just the checked-off task
files themselves). On a `done` feature this reopens it: `done_at` is
cleared, and the next `done` writes it anew.

### `gauntlet done <feature-id>`

Finishes a feature. Preconditions, checked in this order, each refusing
with exit 1 and no state change:

1. `feature.phase == "implement"` — otherwise name the current phase and
   `gauntlet approve <feature-id>`.
2. `specs/<feature-id>/tasks.md` exists and has no `- [ ]` line left —
   otherwise list every unchecked line.
3. `gauntlet verdict --stage ci` passes — otherwise list its `[BLOCK]`
   lines.

On success sets `feature.phase = "done"` (no artifact entry) and
`done_at`, records what the feature took (see `gauntlet estimate`), and prints
`'<feature-id>' is done.` The verdict judges only this repository and only
the current range (`@{u}...HEAD`, falling back as `verdict` does): with
nothing unpushed most gates have no changes to judge, so `done` means
"every task checked and no blocking gate now", not a full re-audit. When
the feature's issue lives in another repository (where the work was
implemented), `done` still checks only this repository: the issue's
`phase:done` label and closing never mean that repository's build or
tests were verified. A `done` feature is no longer in `implement`, so
`task-diff-sync` ignores it.

### `gauntlet link <feature-id> <ref>` and `gauntlet sync [<feature-id>]`

A feature can be mirrored by one GitHub issue. All GitHub access goes
through the user's `gh` CLI and its authentication; no token is ever read
or stored. Every call names its target explicitly (`--repo <owner>/<name>`
on `gh issue`/`gh label`, `repos/<owner>/<name>/…` on `gh api`): the
repository is never inferred from git remotes, because with several
remotes `gh` silently prefers one named `upstream`.

`<ref>` is `<owner>/<name>#<n>`, or `#<n>`/`<n>` resolved against
`[github] repo` (exit 1 naming the key if it is unset or malformed).

`link` exits 1 when the feature is not in state, the ref does not
resolve, the issue cannot be read, or the issue is linked to another
feature. Otherwise it records `issue` (replacing any previous link) and,
with `[github] issues = true`, reconciles the issue at once; with the
opt-in off it says nothing was written. A reconcile failure there is a
warning: the link stands.

`sync` reconciles one linked feature, or every linked feature when no id
is given, each against its own repository, printing one line per write
(or `<owner>/<name>#<n>: up to date`). It exits 1 when `[github] issues`
is off, when the named feature is not linked, or when any reconcile fails
(naming the feature, its repository and `gh`'s error).

Reconcile reads the issue once and sends only the writes that differ, so
a second run sends none and a failed run is repaired by the next:

- **Body block:** Gauntlet owns exactly one region of the issue body,
  between the lines `<!-- gauntlet:start -->` and `<!-- gauntlet:end -->`
  (a marker counts only alone on its own line). It holds
  `specs/<feature-id>/spec.md` followed — once `tasks` is approved — by
  `## Tasks`, one line per checkbox of `tasks.md` (the checkbox and its
  bold title, or the whole first line when there is no bold title).
  Content lines that are exactly a marker are wrapped in backticks.
  Without markers the block is appended below the existing text after a
  `---` rule (or is the whole body when it is empty); with one pair only
  the text between them is replaced. Text outside the block is never
  changed. Damaged markers (missing, duplicated, out of order) are not
  guessed at: the last complete pair ending the body is reused if there
  is one, otherwise a fresh block is appended, and a warning asks a person
  to clean up. Bodies are compared with CRLF→LF and trailing whitespace
  removed, since GitHub drops a body's final newline.
- **Label:** exactly one `phase:<feature.phase>` label; other `phase:*`
  labels are removed and missing ones created in that repository. Labels
  not starting with `phase:` are never touched. The label follows
  `feature.phase`, the most recently *generated* phase.
- **Plan comment:** once `planned` is approved, exactly one comment whose
  first line is `<!-- gauntlet:plan -->`, followed by `plan.md`. Created
  when missing, edited in place when the plan changes, never duplicated;
  nothing is posted before approval. Every other comment is never touched.
- **State:** closed as completed when `feature.phase` is `done`, open
  otherwise (a `done` feature moved back gets its issue reopened).

`gauntlet verdict` and the git hooks never call GitHub.

#### Automatic issue sync

With `[github] issues = true`, every phase command that succeeds —
`specify`, `refine`, `refined`, `plan`, `planned`, `tasks`, `approve`,
`implement`, `done` — reconciles the feature's linked issue afterwards,
printing each write. On `specify` an unlinked feature first gets an issue,
created in `--repo`, else `[github] repo`: titled `<feature-id>: <first
line of the description>` (just `<feature-id>` without one), with a body
that is only the Gauntlet block; the link is recorded and the issue
reconciled. With no target, `specify` writes the spec and warns that no
issue was created. Other commands leave unlinked features alone.

The mirror never blocks the lifecycle: any failure (no `gh`, no network,
no permission, a malformed target) prints exactly one `warning:` line and
the command's exit code is unchanged. A reconcile failure ends with "run
`gauntlet sync <feature-id>` to catch up"; a failed creation says to open
an issue and `gauntlet link` it. With the opt-in off nothing is called
(a `--repo` given anyway is reported as ignored).

### `gauntlet estimate <feature-id> | --tags | --similar <id> | --actual <id> | --report | --backfill`

Estimates a feature's **lead time**: calendar hours from its first
`specify` to `done`, nights and waiting included.

`specs/<feature-id>/estimate.md` is shared by the agent and the engine:

```markdown
---
tags:                      # the agent's
  area: [cli, issues]      #   required
  kind: [new-command]      #   required
  language: [python]
  integration: [gh]
size: M                    # the agent's: S, M, L or XL
estimates:                 # the engine's, one block per phase
  specify:
    lead_time_hours: [4, 12]
    basis: size M default, no history
    calibration: 1.0
    at: '2026-12-20T14:05:00Z'
actual:                    # the engine's, written by `done`
  lead_time_hours: 6.2
  phase_hours: {specify: 0.4, planned: 1.1, tasks: 0.3, implement: 4.4}
  agent_minutes: 35
  files_changed: 14
  lines_changed: 1943
  languages: [markdown, python]
  areas: [cli, docs, src/gauntlet]
  ratio: {specify: 0.78}
  source: state            # or git
  at: '2026-12-20T20:15:00Z'
---

## Key points
```

Tags are lowercase words joined by `-`, in those four dimensions only.
The engine replaces only its own top-level keys (`estimates`, `actual`)
and keeps every other byte — tags, size, comments beside them, prose; a
front matter whose top-level keys are not each on their own line is
refused.

The command writes the block of the feature's current phase — `specify`
until a `tasks` artifact is recorded, `tasks` from then on — leaving the
other one as it was, and prints the range, its basis and the calibration.

**Range.** The history is every other feature whose `estimate.md` has an
`actual` lead time. Each is scored 0–1 by tag overlap: per dimension, the
shared tags over all tags of the two (Jaccard), averaged with weights
`area` 3, `kind` 2, `language` 1, `integration` 1; a dimension empty on
both sides does not count. The basis is the best five with a score above
zero, the newer first on a tie. Four or more give the 25th–75th percentile
of their actual lead times (linear interpolation), three give min–max,
fewer give the size's range from `[estimate]` in `themis.toml`, and
`basis` then says why instead of listing features.

**Calibration.** The range is multiplied by the median of actual over
estimate for the last ten features that have both (the `tasks` estimate
when present, else `specify`), clamped to 0.5–3; it is 1 with fewer than
three. The estimate's midpoint is taken before its own calibration, so a
factor that works does not undo itself.

`--tags` lists the tags in use per dimension with how many features use
each. `--similar <feature-id>` prints the ranked basis with scores and
actual lead times, and writes nothing. An unreadable `estimate.md` of
another feature is one warning and is left out.

Exits 1, writing nothing, when not exactly one of the forms is given,
when the feature is unknown or already `done`
(an estimate made then would only copy the outcome), when `estimate.md`
is missing or unreadable, or when tags or size are missing or invalid,
naming each problem.

**Actual.** `gauntlet done` writes the `actual` block after the feature is
`done`, prints it and reminds the agent to write the key points. A
failure there is one warning and never changes `done`'s exit code;
`--actual <feature-id>` writes the block later (exit 1 when the feature is
not `done` or its start or end cannot be told). A feature with no
`estimate.md` gets one with only this block; an earlier block is replaced.

- `lead_time_hours`: `started_at` to `done_at`; `at` is `done_at`, and the
  history is ordered by it.
- `phase_hours`: `specify` runs from `started_at` to the approval of
  `refined`, `planned` and `tasks` from there to their own approval,
  `implement` to `done_at`. A phase whose ends are unknown or out of order
  (an approval redone later) is left out.
- `source` is `state`, or `git` when at least one time was missing from
  `core/state.json` and came from the commits' author dates: the first
  commit adding `spec.md` (or the earliest start in `cost.md`, when that
  is before it: a spec may be committed long after it was written), and
  the commits where `core/state.json` showed
  each approval and `done` become true (the latest time each did).
- `agent_minutes`: the sum over `cost.md`'s rows of finish minus start,
  or of the written duration when a time is missing; absent when no row
  has either.
- `files_changed`, `lines_changed` (added plus removed), `languages` (by
  extension) and `areas` count the feature's commits — those that changed
  `specs/<feature-id>/tasks.md`, since every task commit checks a box
  there — outside `specs/` and `core/state.json`. An area is the `toth/`
  module of each flow covering the file, else the first two folders of
  its path (`root` for a file in the root). A commit that checks no box is
  not counted. Absent without such commits.
- `ratio`: actual over the midpoint of each estimate, as it was given.

`--backfill` writes the `actual` block of every `done` feature that has
none, the same way, so features finished before the timestamps existed get
theirs from git; it never touches an existing block, and a feature it
cannot measure is one warning.

`--report` prints each feature with an actual, in the order they were
done: its ranges, what it took, inside or outside the range and the ratio
(judged by the `tasks` estimate, else `specify`), or `no estimate`. Then
the trend: the median error (distance from the range's midpoint, as a
percentage of the actual) and the share of actuals inside their range,
for the last five features with both against the up to five before them;
with fewer than six, it says there is not enough history.

### Toth: `toth/` and `gauntlet toth find|index`

`toth/` is the project's knowledge base of mapped flows: the source of
truth for how the code behaves, as `docs/architecture.md` is for how it is
structured. `toth/<module>/<flow>.md` maps one process or flow
(`<module>` and `<flow>` are lowercase words joined by `-`); a module's
`README.md` is its overview and is never read as a flow. A flow spanning
modules lives under the module of its entry point. A project without
`toth/` is valid. `gauntlet init` writes `toth/README.md` (purpose,
layout, how to add a flow, and the index block already holding
`_No flows mapped yet._`, so a fresh project's index is current) and
`toth/glossary.md`, both user-owned.

A flow document starts with YAML front matter:

```markdown
---
module: <module>          # must equal the folder name
flow: <flow>              # must equal the file name without .md
covers: [<glob>, ...]     # files whose change may change this flow (fnmatch; `*` also matches `/`)
verified_at: <commit sha> # the commit this map was checked against
tests: [<path>, ...]      # tests that exercise this flow
---
# Flow: <title>
## Purpose
## Entry point
## Steps            numbered; each cites `path::symbol`
## Diagram          a Mermaid sequenceDiagram; a flowchart too when it branches
## State and data
## Side effects     table: category | effect | reversible
## Invariants
## Pitfalls         each with its fix commit
## Unknowns
```

A document is **unreadable** when its front matter is missing, not valid
YAML or not a mapping, when `module`/`flow` disagree with its location,
or when `covers`/`tests` is not a list of strings. The title is the
`# Flow:` heading (the file name when there is none).

A **reference** is `` `path::symbol` `` in backticks, the path relative
to the project root and containing a `.` or `/` (so `` `std::vec` `` is
not one). It resolves when the file exists and the symbol's last
`.`-separated part occurs in it as a whole word — a textual check, the
same for every language.

`gauntlet toth find <path>... [--json] [--path <root>]` prints each
readable flow whose `covers` matches any given path (relative to the
project root; absolute paths inside it are made relative), one line per
flow: `<document> — <title> — covers <matched paths>`. With `--json`: a
list of `{"path", "title", "matched"}`. No match: prints `no mapped flow
covers <paths>` (or `[]`) and exits 0. Each unreadable document is
reported as one `warning: <document> skipped: <why>` line on stderr.
Exits 1 only when `toth/` is missing.

`gauntlet toth index [--path <root>]` rewrites the lines between the
whole-line `<!-- toth:index:start -->` and `<!-- toth:index:end -->`
markers of `toth/README.md`, leaving the rest byte-for-byte: one entry
per module folder (linked to its `README.md` when present), sorted, with
its flows below it, sorted by file name, as `- [<title>](<module>/<flow>.md)`;
`_No flows mapped yet._` when there are none. Prints `Updated
toth/README.md` or `toth/README.md index is up to date`. Exits 1 when
`toth/`, `toth/README.md` or exactly one well-ordered pair of markers is
missing.

### `gauntlet verdict [--stage precommit|prepush|ci] [--json]`

No feature argument — evaluates the whole project. Runs, in order:

1. **Seven built-in hard gates**, always active:
   - `phase-order`: if source files changed (anything outside `core/`,
     `.git/`, and non-source extensions `.md .toml .lock .json .yaml
     .yml`), a feature must have been in the `implement` phase, with its
     `tasks` approved, when the change was made. An approval on a feature
     that is `done` does not count.
     - At `precommit`: judged against `core/state.json` in the working
       tree.
     - At `prepush`/`ci`: each non-merge commit of the range that changes
       source is judged on its own, with the state file as it was in that
       commit or in its first parent, so a feature may be finished before
       it is pushed. A commit in which a feature reaches `done` counts
       too (a whole feature squashed into one). A commit made before the
       state file existed is not judged; an unreadable one covers
       nothing. The message lists each offending commit as `<short sha>
       <subject>`.
   - `approved-documents`: for every feature that is not `done`, fail if a
     document with an approval differs from the text that was approved
     (its `approved_hash`), or was deleted. It judges the files on disk at
     every stage. The message names each document with the `gauntlet
     reapprove` command for it. An approval with no `approved_hash`, made
     before that field existed, is not judged; the message counts those.
   - `clarifications-resolved`: fail if any `.md` under `specs/` still
     contains `[NEEDS CLARIFICATION`.
   - `task-diff-sync`: for every feature currently in the `implement`
     phase, fail if source changed but its `tasks.md` (or its modules'
     `task-*.md` files) has no `- [x]` checked box yet.
   - `constitution-compliance`: if `core/memory/constitution.md`'s front
     matter has `requires_tests: true`, fail when source changed but no
     changed file path contains `"test"`. Front matter that is unclosed,
     not valid YAML or not a mapping fails the gate, naming the problem.
   - `secret-scan`: fail if any added diff line matches an AWS key
     (`AKIA[0-9A-Z]{16}`), a private-key header, or an
     `api_key`/`secret`/`token`/`password` assignment pattern.
   - `project-checks`, the last to run: run every command under
     `[checks]` in `themis.toml` and fail unless all exit 0.
     - **When:** at `prepush` and `ci`, so also in `gauntlet done`. At
       `precommit` nothing runs and the line is `GUIDE`, as it is with no
       command declared; a command is never guessed.
     - **How:** through the shell, from the project root, in file order,
       one at a time, with no input. Git's repository variables (`git
       rev-parse --local-env-vars`) are removed from the environment: a
       push from a worktree exports `GIT_DIR` to the hook, and a test
       suite that creates repositories would act on the real one.
     - **Limit:** `[verdict] check_timeout_seconds` for each command, 600
       by default; past it the command and everything it started is ended.
     - **Failure message:** `<n> of <m> check(s) failed:`, then per failed
       check `<name>: exit code <n>` (or `exceeded the limit of <n>s`, or
       `could not start: <error>`) and the last 20 lines of its output,
       indented. All commands run even after one failed.
     - The commands see the working tree, not the commits being pushed;
       the message says so when there are uncommitted changes.
     - A check that runs this project's own verdict at these stages fails
       instead of looping (`GAUNTLET_CHECKS_ROOT` in its environment).
     - A malformed `[checks]` or limit fails the gate at every stage,
       naming the key. No other command reads either.
2. **Configurable rule packs** — every `*.yaml` file in
   `themis/rules/builtin/` (shipped by `gauntlet init`) and directly under
   `themis/rules/` (project-authored; not recursive into other
   subdirectories), each with `id`, `description`, `kind`,
   `default_strictness`, `params`. A project-local pack overrides a
   built-in one of the same `id`. Only eight `kind` values have an actual
   checker today; any other checks nothing, never fails, and is reported
   as `GUIDE`, whatever its strictness:
   - `commit_message_pattern` (`params.pattern`, a regex): fail if the
     latest commit's first line doesn't match.
   - `path_requires_companion` (`params.trigger_globs`,
     `params.companion_glob`): if any changed file matches a trigger
     glob, fail unless some changed file also matches the companion glob.
   - `diff_size_limit` (`params.max_changed_lines`): fail if the diff's
     changed-line count exceeds the limit.
   - `import_boundaries`: fail if a line **added** by the change, in a
     file that belongs to a layer, imports something that belongs to a
     layer that layer may not depend on. Params:
     - `layers` (required): `{layer: [glob, ...]}`. A path belongs to the
       first layer (in file order) one of whose `fnmatch` globs matches
       it; `*` also matches `/`. Paths outside every layer are never
       checked and never count as a target.
     - `forbidden` (required): `{layer: [layer, ...]}` — which layers each
       layer must not import. Every name must be a key of `layers`.
     - `python_roots` (optional): folders that hold top-level Python
       packages, e.g. `["src"]`.
     - `jvm_roots` (optional): source folders of Java/Kotlin code, e.g.
       `["src/main/java", "src/main/kotlin"]`.
     - `aliases` (optional): `{prefix: folder}` for JS/TS bare
       specifiers, e.g. `{"@/": "src/"}`.

     Added lines are read from `git diff -U0 -M` over the same range as
     the other rule kinds (staged index at `precommit`; the published
     range at `prepush`/`ci`). `-M` detects renames, so a pure rename or
     move adds no lines; an existing violation on a line the change does
     not touch is not reported.

     **Python** (`.py`, `.pyi`): a line matching `import a.b[ as x][, c]`
     or `from <module> import <names>` yields the module and, for `from`,
     `<module>.<name>` for each name on that line (so `from pkg import
     mod` reaches `pkg/mod.py`); multi-line `from x import (` is caught by
     its first line. An absolute module `a.b` is tried as `a/b.py` then
     `a/b/__init__.py`, at the repository root and then under each
     `python_roots` folder; a relative one (`.x`, `..x`) is resolved from
     the importing file's folder. The first candidate that exists as a
     file decides the target's layer; an import with no existing
     candidate (standard library, third-party) is ignored.

     **JavaScript/TypeScript** (`.ts .tsx .js .jsx .mjs .cjs`): every
     `from "<x>"` on a line (covering `import … from`, `import type …
     from`, `export … from` and the closing line of a multi-line
     `import { … } from`), a side-effect `import "<x>"`, `require("<x>")`
     and `import("<x>")`. A relative specifier (`./`, `../`) is joined to
     the importing file's folder and tried as written, with each of
     `.ts .tsx .js .jsx .mjs .cjs`, as `.ts`/`.tsx` when written with a
     `.js`-family ending, and as `<x>/index.<ending>`. A bare specifier
     is resolved only when it starts with an `aliases` key (the longest
     matching key is replaced by its folder); any other bare specifier
     (a package) is ignored.

     **Java/Kotlin** (`.java .kt .kts`): `import a.b.C`, `import static
     a.b.C.m`, `import a.b.*` and Kotlin's `import a.b.C as D`. Under the
     repository root and then each `jvm_roots` folder, the import is
     tried as a class file (`a/b/C.java`, `a/b/C.kt`, and shorter
     prefixes for static members and nested classes), then as its
     package folder (`a/b/`); a folder candidate's layer is matched with
     a trailing `/`, so a glob like `src/main/kotlin/com/x/infra/*`
     covers it. Packages that do not mirror folders are not resolved.

     Each violation reads `<file>:<line>: <layer> imports <layer>
     (<the added line, stripped>)`, one per target layer per line; the
     result message is `<n> forbidden import(s): ` followed by the
     violations joined with `; `. With none, it passes with `no forbidden
     imports in added lines`. Malformed params fail with `Invalid
     import_boundaries params: <problem>`.

     Detection is pattern-based, line by line, not a parser: an
     import-shaped line inside a string or docstring counts, and dynamic
     imports (`importlib.import_module(name)`, `__import__`) are never
     seen; a Python namespace package (a folder with no `__init__.py`)
     imported as a whole resolves to no file and is ignored.
   - `toth_freshness` (no params): fail when a changed path outside
     `toth/` matches a readable flow document's `covers` and that
     document is not among the changed paths. Message: `Mapped flow(s)
     may be stale: <document> covers <paths>, changed without it; … —
     update the map, or confirm it still holds and refresh its
     verified_at, in this commit.`
   - `toth_references` (no params): over every flow document, fail on an
     unreadable document, a `path::symbol` that does not resolve, a
     `covers` glob matching no project file, or a `tests` path that does
     not exist (see "Toth" above). Message: `<n> broken toth/
     reference(s): ` followed by each `<document>: <problem>`, joined
     with `; `. Project files are every file under the root except in
     `.git`, `.venv`, `node_modules` and `__pycache__`.
   - `toth_index` (no params): fail when `toth/README.md` is missing,
     has no single well-ordered marker pair, or its block differs from
     what `gauntlet toth index` writes (message ends `index is out of
     date — run gauntlet toth index`).

   - `handoff_log_required` (its params are not read by the check): fail
     when the change adds a `- [x]` line to `specs/<feature-id>/tasks.md`
     and that feature's `progress.md` is not among the changed paths.
     Shipped as `GR-session-handoff`, `soft`.

   The three `toth_*` kinds pass with `no toth/ folder` when the project has none. They
   ship as the built-in rules `GR-toth-freshness`, `GR-toth-references`
   and `GR-toth-index`, all `soft`.

   The other guardrail `kind`s documented in `themis/README.md`
   (`task_scope_limit`, `architecture_and_duplication_check_required`,
   `cross_project_change_requires_handoff`, `sensor_exit_code_required`,
   `completion_verification_required`) have no
   automated checker yet anywhere in this contract — they stay soft,
   agent-enforced instructions until this engine's `verdict` grows one.

`--stage precommit` diffs the staged index against HEAD; `prepush`/`ci`
diff the range being published (falling back through `@{u}...HEAD` →
`HEAD~1..HEAD` → the full tree). Each gate/rule's `strictness` comes from
`themis.toml`'s `[gates]` table (keyed by gate/rule id), defaulting to
`hard` for the built-in gates and to each rule's own `default_strictness`
otherwise. A gate is *blocking* only when `strictness == "hard"` and it
failed — `soft`/`off` gates still report but never fail the run.

Exit `0` if no gate is blocking, `1` otherwise. With `--json`, emit
`{"results": [{"id", "passed", "strictness", "blocking",
"evaluated", "message"}, ...],
"verdict": "pass"|"fail"}`; without it, emit one `[PASS|BLOCK|WARN|GUIDE]
(strictness) id: message` line per gate followed by a `Verdict: PASS` /
`Verdict: FAIL — N hard gate(s) blocking.` summary line. `evaluated` is
`false`, and the line says `GUIDE`, when nothing was checked; `passed` is
then `true`, meaning only that nothing failed.

## `themis.toml`

```toml
[project]
name = "my-harness"
mode = "standalone"        # or "hub" for multi-module projects

[phases]
require_approval = ["specify", "refined", "planned", "tasks"]

[gates]
# gate-or-rule-id = "hard" | "soft" | "off"

[checks]                   # optional; the project's own checks, name = command line
tests = "pytest -q"        # run on push and `gauntlet done`; see `project-checks`

[approvals]                # optional
require_terminal = false   # true: only a person in a terminal can approve

[verdict]                  # optional
check_timeout_seconds = 600   # limit for each command under [checks]

[assistants]
enabled = ["claude-code"]

[guardrails]
test_coverage_threshold = 80.0   # advisory only — nothing measures against it automatically

[github]                   # optional; omitted = issues off, no default repository
issues = false             # true lets Gauntlet write to GitHub issues
repo = "<owner>/<name>"    # optional default target for --repo and '#<n>' references

[claude]                   # optional
plugins = ["cartographer", "claude-mem", "headroom"]   # omitted = all three

[estimate]                 # optional; lead time in hours per size, [min, max]
S = [1, 4]                 # these are the defaults, also for a size left out
M = [4, 12]
L = [12, 36]
XL = [36, 96]
```

`[estimate]` is what `gauntlet estimate` gives a feature while there is
too little history; a value that is not `[min, max]` with `0 < min <= max`
makes that command exit 1, and no other command reads it.

`[claude] plugins` chooses which Claude Code plugins `gauntlet init`
declares (see `gauntlet init`); removing one later does not remove its
entries from `.claude/settings.json`, so delete them there by hand.

`[github] issues = true` publishes each linked feature's spec, plan and
task list to its issue's repository — public content in a public
repository; it is off by default. With it off, the only GitHub access is
the explicit read done by `link` (and `specify --from-issue`). `repo`, when
present, must be `<owner>/<name>`; a command that needs it otherwise exits
1 naming `[github] repo`. Writes need `gh` write access to the feature's
repository: fork contributors usually lack triage rights upstream, so
their syncs fail with a warning and a maintainer's next sync catches the
issue up.
