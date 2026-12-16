# Feature Specification: issue-sync

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

Keep a GitHub issue in step with each feature's spec-driven lifecycle.
A feature is linked to one issue — in whichever repository the work will
be implemented, not necessarily this one — either by creating the issue
from the spec, by linking an existing issue, or by starting the spec from
an existing issue. From then on every phase command reconciles that issue
with `core/state.json` and the feature's documents: a `phase:*` label
shows where the feature is, a Gauntlet-owned block of the issue body
carries the approved spec and a synced task checklist, the plan is posted
once it is approved, and the issue is closed when the feature is done.
Text people wrote in the issue outside that block is never touched.

### Why

Today the lifecycle lives only in a local `core/state.json`. An issue
created from a spec (as `eMePeDev/Gauntlet#1` was, for `init`) is a static
copy the moment it is posted: nobody looking at GitHub can tell whether
the spec was refined, the plan approved, or how many tasks are done, and
keeping it current by hand is exactly the drift this harness exists to
prevent. Specs are also often written here for work that lands in another
repository, and work often starts as an issue someone already opened; both
have to be first-class, not workarounds.

## User Scenarios

- **Starting a feature with an issue.** With `[github] issues = true` in
  `themis.toml`, `gauntlet specify checkout "…" --repo acme/shop` writes
  the spec as today, creates an issue in `acme/shop` titled
  `checkout: <first line of the description>` whose body is the
  Gauntlet block holding the spec, labels it `phase:specify`, and records
  `{"repo": "acme/shop", "number": N}` for the feature. Without `--repo`,
  the `[github] repo` default is used; with neither, `specify` still
  writes the spec and warns that no issue was created because no target
  repository was given.
- **The spec lives here, the work lives elsewhere.** The spec, plan,
  tasks and `done` all stay in this repository; only the issue lives in
  the repository where the code will be written (`acme/shop` above), so
  the people working there see the lifecycle where they work.
- **Starting from an existing issue.** `gauntlet specify payments
  --from-issue acme/shop#42` reads issue #42, writes
  `specs/payments/spec.md` from the template with the issue's title as the
  Summary, a link back to the issue, and the issue's original body quoted
  under a `## Source issue` section, and links the feature to
  `acme/shop#42`. The other sections carry the usual clarification
  markers, so `refine` drives the agent to turn the issue into a real
  spec. Reading the issue is allowed even with `[github] issues = false`,
  because the user asked for that issue explicitly in that command;
  nothing is written to GitHub unless the opt-in is on.
- **Linking an existing issue to an existing spec.** `gauntlet link init
  eMePeDev/Gauntlet#1` records the link for the already-specified `init`
  feature and reconciles it immediately, without touching `specs/init/`.
  `#1` or `1` alone resolve against `[github] repo`.
- **Moving through phases.** After `gauntlet refined init` the Gauntlet
  block becomes the approved spec and the label becomes `phase:planned`;
  after `planned` the approved plan is posted as a comment and the label
  becomes `phase:tasks`; after `approve` the block gains a task checklist
  mirroring `tasks.md` and the label becomes `phase:implement`.
- **Implementing.** An agent checks off tasks in `tasks.md` and runs
  `gauntlet sync init` (the `/gauntlet-implement` wrapper tells it to);
  the issue's checklist follows.
- **People keep writing in the issue.** Someone edits the issue's
  description above the Gauntlet block or adds comments: sync leaves all
  of it alone. Only the text between the block's markers, the
  `phase:*` label, the plan comment and the open/closed state are
  Gauntlet's.
- **Working from a fork.** A contributor's clone has two remotes,
  `origin` (their fork) and `upstream` (the original). Sync targets only
  the repository recorded for the feature, never the one `gh` would pick
  from remotes. Their `gh` can usually read those issues but lacks the
  triage permission to label or close them, so those writes fail with
  the standard warning and the issue is caught up by the next sync a
  maintainer runs.
- **Offline or unauthenticated.** Without `gh`, without network, or with
  a token that cannot write to the feature's repository, every phase
  command still succeeds exactly as it does today and prints one warning
  saying the issue was not updated and that `gauntlet sync <feature-id>`
  will catch it up.
- **Finishing.** With every task in `tasks.md` checked, the agent runs
  `gauntlet done init`. It runs the same checks as `gauntlet verdict
  --stage ci`; if they pass, the feature enters the terminal `done` phase
  and its linked issue is labelled `phase:done` and closed as completed.
  If any task is unchecked or the verdict fails, `done` exits 1 naming
  what is missing, and nothing changes. Completion is therefore a
  sensor-backed decision (`GR-sensor-verified-done`), never inferred from
  the last checkbox (decided 2026-12-16).

## Functional Requirements

1. **Opt-in for writes.** Gauntlet writes to GitHub (creates issues,
   edits bodies, labels, comments, closes) only when `themis.toml` has
   `[github] issues = true`. Default off: in a public repository every
   synced spec and plan becomes public content. The only GitHub access
   allowed with the opt-in off is the read performed by `specify
   --from-issue` and `link` (FR4), which the user requests explicitly.
   `[github] repo = "<owner>/<name>"` is an optional default target;
   when present it must be a well-formed `<owner>/<name>`, otherwise any
   command that needs it exits 1 (or, for auto-sync, warns) naming the
   key. `GauntletConfig` loads the `[github]` table and its `save`
   round-trips it (today unknown tables are dropped on save).
2. **State.** Each feature in `core/state.json` gains an optional
   `"issue": {"repo": "<owner>/<name>", "number": <n>}` field (absent or
   `null` = not linked). The repository is stored per feature, so links
   stay valid whatever `[github] repo` later becomes, and features of one
   project can point at issues in different repositories. One issue is
   linked to at most one feature: linking an issue already linked to
   another feature exits 1 naming that feature. `docs/ENGINE.md`'s state
   schema and its `themis.toml` schema document the field and the
   `[github]` table.
3. **Transport.** All GitHub access goes through the `gh` CLI, using the
   user's existing `gh` authentication; Gauntlet never reads, stores or
   asks for a token. Every call names its target explicitly — `--repo
   <the feature's repo>` on `gh issue`/`gh label` commands and
   `repos/<owner>/<name>/…` paths on `gh api` — and never relies on the
   repository `gh` infers from git remotes. With several remotes (the
   usual fork setup) `gh` silently prefers the one named `upstream`
   (verified 2026-12-16: a checkout with `origin` = this repo and
   `upstream` = another repo listed the other repo's issues, with no
   prompt or warning), so an inferred target could relabel, rewrite or
   close an unrelated issue that merely shares the number.
4. **Choosing the issue.** A target is always explicit: an `--repo
   <owner>/<name>` argument, an `<owner>/<name>#<n>` reference, or the
   `[github] repo` default — never a git remote.
   - `gauntlet specify <feature-id> "<description>" [--repo
     <owner>/<name>]` creates and links an issue when the feature has
     none and the opt-in is on; without any target it writes the spec and
     warns that no issue was created.
   - `gauntlet specify <feature-id> --from-issue <ref>` (`<ref>` =
     `<owner>/<name>#<n>`, or `#<n>`/`<n>` with the default) reads the
     issue, writes `spec.md` as described in "Starting from an existing
     issue", records the `specify` artifact and the link. It exits 1,
     changing nothing, when `specs/<feature-id>/spec.md` already exists
     (importing never overwrites a spec), when the issue cannot be read,
     or when the issue is already linked to another feature.
     `--from-issue` and a description are mutually exclusive.
   - `gauntlet link <feature-id> <ref> [--path]` links an existing issue
     to an existing feature: exit 1 if the feature is not in state, the
     issue cannot be read, or it is linked to another feature. Relinking
     a feature replaces its link; nothing else ever unlinks.
5. **The Gauntlet block.** Gauntlet owns exactly one region of the issue
   body, between `<!-- gauntlet:start -->` and `<!-- gauntlet:end -->`.
   An issue Gauntlet creates has a body that is only that block. When a
   feature is linked to an issue it did not create (`link`,
   `--from-issue`), the block is appended below the existing text,
   separated by a horizontal rule; the existing text stays exactly as it
   was. Sync rewrites only the block's content (and re-appends the block
   if someone deleted it); everything outside it, and every comment
   other than the plan comment, is never modified.
6. **Reconcile, don't replay.** One function brings an issue to the
   state the repository describes, whatever happened before; it is
   idempotent, so a sync that failed earlier is fully repaired by the
   next one, and it only sends the writes that differ. It sets:
   - **Label:** exactly one `phase:<feature.phase>` label (values from
     `PHASE_ORDER`), removing any other `phase:*` label; missing labels
     are created in the feature's repository. Non-`phase:*` labels are
     never touched.
   - **Block content:** the current `specs/<feature-id>/spec.md`,
     followed — once `tasks` is approved — by a `## Tasks` section that
     mirrors every `- [ ]` / `- [x]` line of `tasks.md`.
   - **Plan comment:** once `planned` is approved, one comment holding
     `plan.md`, identified by a `<!-- gauntlet:plan -->` marker; edited
     in place if the plan changes, never duplicated.
   - **State:** closed (reason: completed) when `feature.phase` is
     `done`, open otherwise — so if a `done` feature is moved back (e.g.
     re-specified), the next sync reopens its issue.
7. **`gauntlet done <feature-id> [--path]`** — a new terminal phase.
   Precondition: `feature.phase == "implement"` (run `gauntlet approve`
   first). It then requires every `- [ ]` in `specs/<feature-id>/tasks.md`
   to be `- [x]` and `run_verdict(root, "ci")` to pass; otherwise exit 1
   listing the unchecked tasks or the blocking gates, with no state
   change. On success it sets `feature.phase = "done"` (no artifact
   entry, like `implement`) and syncs the issue. `PHASE_ORDER` gains
   `done` after `implement`, and `docs/ENGINE.md` documents the command
   and the phase. This command works with `[github] issues = false` too:
   finishing a feature is part of the lifecycle, the issue is only its
   mirror. The `task-diff-sync` gate keeps applying only to features in
   `implement`, so a `done` feature never blocks commits.
8. **When it runs.** Automatically at the end of every phase command
   that changed state (`specify`, `refine`, `refined`, `plan`, `planned`,
   `tasks`, `approve`, `implement`, `done`) for a linked feature, and on
   demand with `gauntlet sync [<feature-id>] [--path]` (all linked
   features when no id is given). `gauntlet verdict` and the git hooks
   never call GitHub: commits and pushes stay offline-safe and fast.
9. **Never blocks the lifecycle.** A sync failure inside a phase command
   prints a single warning and leaves that command's exit code
   unchanged. `gauntlet sync` itself exits 1 on failure, naming the
   feature, its repository and `gh`'s error, since syncing is its whole
   job; with the opt-in off it exits 1 saying so.
10. **Wrappers.** `/gauntlet-specify` mentions `--repo` and
    `--from-issue`; `/gauntlet-implement` (and the scaffold copies, once
    `init` lands) tells the agent to run `gauntlet sync <feature-id>`
    after checking off tasks, and `gauntlet done <feature-id>` once all
    are checked.
11. **Tests** use a fake `gh` executable placed first on `PATH` in a temp
    directory that records its arguments and replays canned responses; no
    test touches the network. Covered: opt-in off (no write call; only
    the explicit reads of `--from-issue`/`link`), specify-creates with
    `--repo`, with the default, and with no target (warning, no call);
    `--from-issue` (spec content, link recorded, refusal on an existing
    spec, on an unreadable issue and on an issue linked elsewhere);
    `link` with full and short references; issues in two different
    repositories for two features; label exclusivity; the block created,
    appended below existing text, re-appended after deletion, and text
    outside it left byte-identical; the tasks section; plan comment
    created then edited (not duplicated); idempotency (second sync issues
    no write); `gh` missing / failing (phase command still exits 0 with a
    warning; `sync` exits 1); and `done`: refused before `implement`,
    refused with an unchecked task, refused on a failing verdict, and on
    success closes the issue — plus a reopened issue after a `done`
    feature moves back.

## Out of Scope

- One feature tracked by issues in **several** repositories at once
  (hub-mode modules, `specs/<id>/tasks/<module>/task-*.md`): one feature,
  one issue.
- Verifying code that lives in another repository. When the issue lives
  where the work is implemented, `done`'s verdict still runs on this
  repository only (tasks checked here, gates on this repository's diff);
  checking the other repository's build or tests is hub-mode work.
- GitHub Projects boards / status fields, milestones, assignees.
- Syncing anything from GitHub back into the repository beyond the
  one-time import of `--from-issue`: the repository is the source of
  truth for the Gauntlet block, and edits made inside it on GitHub are
  overwritten by the next sync.
- Other forges (GitLab, Gitea) and any direct use of the GitHub API or
  tokens.
- Running sync from `verdict` or git hooks (FR8).
- Migrating features specified before this lands: they are linked with
  `gauntlet link` by hand (e.g. `gauntlet link init eMePeDev/Gauntlet#1`).

## Open Questions

- None. Decisions taken on 2026-12-16:
  - closing rule — option (b), an explicit, verdict-backed
    `gauntlet done <feature-id>`;
  - the target repository is always explicit and never inferred from git
    remotes, after testing showed `gh` silently picks `upstream`;
  - the issue lives in the repository where the work is implemented, and
    its repository is stored per feature;
  - a spec can start from an existing issue (`specify --from-issue`);
  - Gauntlet owns only a marked block of the issue body, so people's own
    text in the issue is never overwritten.
- Sequencing (a constraint, not an open question): this changes
  `docs/ENGINE.md` (state schema, `themis.toml` schema, the spec template
  for imported issues, a new `done` phase). The `init` spec has already
  decided that ENGINE.md becomes Gauntlet-owned and hand-editable, but
  `AGENTS.md` keeps the "never hand-edit" rule until `init`'s
  self-description task lands, so this feature's implementation starts
  after that task.
