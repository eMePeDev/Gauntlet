# Feature Specification: issue-sync

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

Keep a GitHub issue in step with each feature's spec-driven lifecycle.
A feature can be linked to one issue; from then on every phase command
reconciles that issue with `core/state.json` and the feature's documents:
a `phase:*` label shows where the feature is, the issue body carries the
approved spec and a synced task checklist, the plan is posted once it is
approved, and the issue is closed when the feature is done.

### Why

Today the lifecycle lives only in a local `core/state.json`. An issue
created from a spec (as `eMePeDev/Gauntlet#1` was, for `init`) is a static
copy the moment it is posted: nobody looking at GitHub can tell whether
the spec was refined, the plan approved, or how many tasks are done, and
keeping it current by hand is exactly the drift this harness exists to
prevent.

## User Scenarios

- **Starting a feature with an issue.** With `[github] issues = true` in
  `themis.toml`, `gauntlet specify checkout "…"` writes the spec as today,
  creates an issue titled `checkout: <first line of the description>`
  whose body is the spec, labels it `phase:specify`, and records its
  number in `core/state.json`.
- **Linking an existing issue.** `gauntlet link init 1` records issue #1
  for the already-specified `init` feature and reconciles it immediately
  (label, body), without touching `specs/init/`.
- **Moving through phases.** After `gauntlet refined init` the issue body
  becomes the approved spec and the label becomes `phase:planned`; after
  `planned` the approved plan is posted as a comment and the label becomes
  `phase:tasks`; after `approve` the body gains a task checklist mirroring
  `tasks.md` and the label becomes `phase:implement`.
- **Implementing.** An agent checks off tasks in `tasks.md` and runs
  `gauntlet sync init` (the `/gauntlet-implement` wrapper tells it to);
  the issue's checklist follows.
- **Offline or unauthenticated.** Without `gh`, without network, or with
  a token that cannot write issues, every phase command still succeeds
  exactly as it does today and prints one warning saying the issue was
  not updated and that `gauntlet sync <feature-id>` will catch it up.
- **Finishing.** With every task in `tasks.md` checked, the agent runs
  `gauntlet done init`. It runs the same checks as `gauntlet verdict
  --stage ci`; if they pass, the feature enters the terminal `done` phase
  and its linked issue is labelled `phase:done` and closed as completed.
  If any task is unchecked or the verdict fails, `done` exits 1 naming
  what is missing, and nothing changes. Completion is therefore a
  sensor-backed decision (`GR-sensor-verified-done`), never inferred from
  the last checkbox (decided 2026-12-16).

## Functional Requirements

1. **Opt-in.** Nothing reaches GitHub unless `themis.toml` has
   `[github] issues = true`. Default off: in a public repository every
   synced spec and plan becomes public content. `GauntletConfig` loads
   the `[github]` table and its `save` round-trips it (today unknown
   tables are dropped on save).
2. **State.** Each feature in `core/state.json` gains an optional
   `"issue": <number>` field (absent or `null` = not linked).
   `docs/ENGINE.md`'s state schema and its `themis.toml` schema document
   the field and the `[github]` table.
3. **Transport.** All GitHub access goes through the `gh` CLI run in the
   project root, so it targets the repository `gh` resolves from the git
   remote and uses the user's existing `gh` authentication. Gauntlet
   never reads, stores or asks for a token.
4. **Linking.** `gauntlet specify` creates and links an issue when the
   feature has none (FR1 permitting). `gauntlet link <feature-id>
   <issue-number> [--path]` links an existing issue (exit 1 if the
   feature does not exist in state or the issue cannot be read; relinking
   replaces the number). `link` is the only way to change a link; nothing
   else ever unlinks.
5. **Reconcile, don't replay.** One function brings an issue to the
   state the repository describes, whatever happened before; it is
   idempotent, so a sync that failed earlier is fully repaired by the
   next one. It sets:
   - **Label:** exactly one `phase:<feature.phase>` label (values from
     `PHASE_ORDER`), removing any other `phase:*` label; missing labels
     are created in the repository. Non-`phase:*` labels are never
     touched.
   - **Body:** the current `specs/<feature-id>/spec.md`, followed — once
     `tasks` is approved — by a `## Tasks` section that mirrors every
     `- [ ]` / `- [x]` line of `tasks.md`, delimited by
     `<!-- gauntlet:tasks:start -->` / `<!-- gauntlet:tasks:end -->`
     markers. Updated only when the computed body differs.
   - **Plan comment:** once `planned` is approved, one comment holding
     `plan.md`, identified by a `<!-- gauntlet:plan -->` marker; edited
     in place if the plan changes, never duplicated.
   - **State:** closed (reason: completed) when `feature.phase` is
     `done`, open otherwise — so if a `done` feature is moved back (e.g.
     re-specified), the next sync reopens its issue.
6. **`gauntlet done <feature-id> [--path]`** — a new terminal phase.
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
7. **When it runs.** Automatically at the end of every phase command
   that changed state (`specify`, `refine`, `refined`, `plan`, `planned`,
   `tasks`, `approve`, `implement`) for a linked feature, and on demand
   with `gauntlet sync [<feature-id>] [--path]` (all linked features when
   no id is given). `done` (FR6) counts as a phase command. `gauntlet verdict` and the git hooks never call
   GitHub: commits and pushes stay offline-safe and fast.
8. **Never blocks the lifecycle.** A sync failure inside a phase command
   prints a single warning and leaves that command's exit code
   unchanged. `gauntlet sync` itself exits 1 on failure, naming the
   feature and `gh`'s error, since syncing is its whole job.
9. **Wrappers.** `/gauntlet-implement` (and the scaffold copy, once
   `init` lands) tells the agent to run `gauntlet sync <feature-id>`
   after checking off tasks, and `gauntlet done <feature-id>` once all
   are checked.
10. **Tests** use a fake `gh` executable placed first on `PATH` in a temp
   directory that records its arguments and replays canned responses; no
   test touches the network. Covered: opt-in off (no `gh` call at all),
   specify-creates, link, label exclusivity, body with and without the
   tasks section, plan comment created then edited (not duplicated),
   idempotency (second sync issues no write), `gh` missing / failing
   (phase command still exits 0 with a warning; `sync` exits 1), and
   `done`: refused before `implement`, refused with an unchecked task,
   refused on a failing verdict, and on success closes the issue — plus
   a reopened issue after a `done` feature moves back.

## Out of Scope

- GitHub Projects boards / status fields, milestones, assignees.
- Hub-mode per-module task files (`specs/<id>/tasks/<module>/task-*.md`).
- Syncing anything from GitHub back into the repository: the repository
  is the source of truth; edits made on the issue are overwritten by the
  next sync.
- Other forges (GitLab, Gitea) and any direct use of the GitHub API or
  tokens.
- Running sync from `verdict` or git hooks (FR6).
- Retro-linking: features specified before this lands are linked with
  `gauntlet link` by hand (e.g. `gauntlet link init 1`).

## Open Questions

- None. The closing rule was settled on 2026-12-16 as option (b): an
  explicit, verdict-backed `gauntlet done <feature-id>`.
- Sequencing (a constraint, not an open question): this changes
  `docs/ENGINE.md` (state schema, `themis.toml` schema, a new `done`
  phase). The `init` spec has already decided that ENGINE.md becomes
  Gauntlet-owned and hand-editable, but `AGENTS.md` keeps the
  "never hand-edit" rule until `init`'s self-description task lands, so
  this feature's implementation starts after that task.
