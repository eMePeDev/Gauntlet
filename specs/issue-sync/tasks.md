# Tasks: issue-sync

Generated from `specs/issue-sync/plan.md`. Check off tasks as you
implement them — `gauntlet verdict` checks these boxes against your diff.

Starts after `init`'s task F (ENGINE.md becomes hand-editable). Each task is
an independently demonstrable vertical slice (`GR-mvp-sized-tasks`), gets its
own commit (`GR-commit-per-flow`), and updates the `docs/ENGINE.md` paragraph
for what it adds in that same commit. No test touches the network.

- [ ] **A — `gauntlet done` terminal phase.** Add `"done"` to
      `PHASE_ORDER`; `run_done` in `phases.py` and `gauntlet done
      <feature-id> [--path]` in `cli.py`: precondition `feature.phase ==
      "implement"`, every `- [ ]` in `tasks.md` checked, and
      `run_verdict(root, "ci")` passing; on success `feature.phase =
      "done"`. ENGINE.md: `done` in the phase order, the command, and the
      note that its verdict judges only this repository's current range.
      **DoD:** tests on temp git repos: refused before `implement` (names
      `gauntlet approve`), refused with an unchecked task (lists it),
      refused on a failing verdict (lists the blocking gate), each with
      `core/state.json` byte-identical afterwards; succeeds when all hold
      and leaves `phase: "done"`; a `done` feature does not trip
      `task-diff-sync`. Works with no `[github]` table at all.

- [ ] **B — link and sync: label and open/closed state.** Add `[github]
      issues`/`repo` to `GauntletConfig` (round-trip, `repo` validation),
      `IssueRef` + `parse_ref`, the `issue` object on `FeatureState`
      (emitted only when set) and `feature_for_issue`, `GhClient` with
      fully targeted calls, `tests/fake_gh.py` (per-repository store,
      call log, refuses untargeted calls, can fail or be absent), and
      `gauntlet link` / `gauntlet sync` reconciling the `phase:*` label
      (exclusive, missing labels created, other labels untouched) and
      open/closed state. ENGINE.md: `issue` in the state schema,
      `[github]` in the `themis.toml` schema (with the public-content and
      permission notes), and the `link`/`sync` section.
      **DoD:** tests: `link` with `owner/name#N`, `#N` and `N` (default
      repo), refused for an unknown feature, an unreadable issue and an
      issue linked to another feature; `link` with the opt-in off records
      the link and makes no write call; `sync` exits 1 with the opt-in
      off; two features linked to issues in two repositories each touch
      only their own (asserted from the fake's log); label swap leaves a
      non-`phase:*` label in place; a `done` feature's issue is closed and
      reopened after it moves back; a second `sync` makes no write call;
      a malformed `[github] repo` exits 1 naming the key; existing
      `core/state.json` files load and save without diff.

- [ ] **C — the Gauntlet body block with the task checklist.**
      `block_content` and `merge_block` in `issues.py` (markers
      `<!-- gauntlet:start -->`/`end`, append below existing text after a
      rule, replace only inside the markers, re-append if deleted,
      malformed markers → warn and append a fresh block), body
      normalisation before comparing, and the `## Tasks` section once
      `tasks` is approved; `reconcile` edits the body through it.
      **DoD:** unit tests of `merge_block` for create, append, replace,
      re-append and malformed markers, asserting text outside the block is
      byte-identical; a sync after checking one task in `tasks.md` flips
      exactly that line in the issue; a second sync makes no write even
      though the fake strips the trailing newline like GitHub.

- [ ] **D — plan comment.** Once `planned` is approved, one comment with
      `<!-- gauntlet:plan -->` + `plan.md`, found by its marker and edited
      in place when the plan changes; other comments never touched.
      **DoD:** tests: first sync after `planned` creates exactly one plan
      comment; editing `plan.md` and syncing edits that comment (comment
      count unchanged); a pre-existing human comment is byte-identical
      afterwards; an unapproved plan posts nothing.

- [ ] **E — auto-sync and issue creation on `specify`.** `specify --repo
      <owner>/<name>`; `_sync_quietly` after `specify`, `refine`,
      `refined`, `plan`, `planned`, `tasks`, `approve`, `implement` and
      `done`: no-op with the opt-in off, creates the issue (title
      `<feature-id>: <first line>`, body = the block) for an unlinked
      feature on `specify`, otherwise reconciles; any error becomes one
      warning ending in "run `gauntlet sync <feature-id>` to catch up" and
      never changes the exit code. `verdict` and hooks untouched.
      **DoD:** tests: `specify --repo` creates and links in that
      repository; `specify` with only `[github] repo` uses it; with no
      target it writes the spec, warns, and makes no `gh` call; with the
      fake `gh` absent and then failing, every phase command still exits
      as before and prints exactly one warning; a full `specify` →
      `approve` run against the fake leaves the issue at
      `phase:implement` with the checklist; `gauntlet verdict` makes no
      `gh` call (empty log).

- [ ] **F — `specify --from-issue`.** `render_spec_from_issue` in
      `templates.py` (issue title as Summary + `Imported from
      <owner>/<name>#<n>.`, original body blockquoted under `## Source
      issue`, the other sections with their usual clarification markers)
      and `--from-issue <ref>` on `specify`, mutually exclusive with the
      description: reads the issue even with the opt-in off, refuses when
      `spec.md` exists, the issue is unreadable or linked elsewhere,
      records the `specify` artifact and the link, and appends the block
      only with the opt-in on. ENGINE.md documents the variant template.
      **DoD:** tests: imported spec content (title, link, quoted body
      whose headings and checkboxes are prefixed by `> `), link recorded;
      `gauntlet refine` on it exits 1 listing the template's markers;
      refusals leave no `specs/<id>/` and no state change; with the
      opt-in off the fake's log shows only the read.

- [ ] **G — contract wrap-up, wrappers and dogfood.** Review
      `docs/ENGINE.md` end to end for the whole feature (explicit targets,
      the body block, reconcile semantics, exit codes, the limit that
      `done` never checks another repository's code); update the
      `gauntlet-specify` (`--repo`, `--from-issue`) and
      `gauntlet-implement` (`sync`, then `done`) wrappers in
      `src/gauntlet/scaffold/` and refresh them here with `gauntlet init`.
      Then, **only with the user's explicit go-ahead** (it publishes to
      the public repository): set `[github] issues = true` and `repo =
      "eMePeDev/Gauntlet"` in `themis.toml`, run `gauntlet link init
      eMePeDev/Gauntlet#1` and `gauntlet sync init`.
      **DoD:** the scaffold drift test passes; on the real issue #1 the
      `phase:*` label matches `init`'s phase, the Gauntlet block sits below
      the old manual copy (which the user then removes by hand), and a
      second `gauntlet sync init` reports no writes.
