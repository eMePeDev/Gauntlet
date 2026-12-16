# Progress: issue-sync

Handoff record per `GR-session-handoff`. Read this before starting work on
`issue-sync`; update it after every implemented task.

## 2026-12-16 — task G done: all issue-sync tasks (A–G) complete

**Done**
- ENGINE.md reviewed end to end: wrapper table lists `--from-issue`,
  `sync`, `done`; `done` states that it never verifies another
  repository's code even when the issue lives there.
- Scaffold wrappers: `gauntlet-specify` (`--from-issue`, `--repo`) and
  `gauntlet-implement` (`sync` after checking tasks, then `done`),
  refreshed here with `gauntlet init`; drift test passes. Suite: 173.
- Dogfood, with the user's go-ahead: `themis.toml` `[github] issues =
  true`, `repo = "eMePeDev/Gauntlet"`; `gauntlet link init
  eMePeDev/Gauntlet#1` → body block appended below the old manual copy,
  label `phase:implement` created and applied, plan comment posted; the
  real `gh` accepted every call. Second `gauntlet sync init` → "up to
  date" (real GitHub normalises bodies the way the code expects).
  `core/state.json` now records `init`'s link.

**Broken, skipped or pending**
- The old manual copy of the spec above the `---` in issue #1 is the
  user's to delete by hand (Gauntlet never touches text outside its block).
- `issue-sync` itself has no issue (it was specified before this
  existed); `init` qualifies for `gauntlet done init`, which would close
  #1 — both the user's call.
- With issues on, every phase command in this repo now publishes linked
  features' docs to the public repo.

**Current state**
- Feature `issue-sync` implemented end to end; still in phase `implement`.

**Next**
- User decisions: `gauntlet done init` / `gauntlet done issue-sync`, and
  whether to link `issue-sync` to an issue.

## 2026-12-16 — task F done

**Done**
- `templates.py`: `render_spec_from_issue` (title as Summary + "Imported
  from <ref>.", the four marker sections, `## Source issue` with the body
  blockquoted; empty bodies get a placeholder line).
- `phases.py`: `run_specify_from_issue` (refuses to overwrite, records
  the `specify` artifact and the link).
- `cli.py`: `specify --from-issue <ref>`, exclusive with a description and
  with `--repo`; refusals checked before any write (ref, existing spec,
  linked elsewhere, unreadable issue); with the opt-in on it reconciles
  (appends the block below the issue's text, adds the label).
- `tests/test_specify_from_issue.py` (10). Suite: 173 passed.
- ENGINE.md: the `--from-issue` subsection with its template.

**Broken, skipped or pending**
- An issue body that itself contains the clarification marker text would
  carry a marker inside the quote; `refine` would then list it too.
  Acceptable. (Note to self: never write that marker text anywhere under
  `specs/` — the clarifications-resolved gate matches it literally, as
  this very entry's first draft showed.)

**Current state**
- All engine work for issue-sync is in; only G (contract review,
  wrappers, dogfood on issue #1) remains.

**Next**
- Task G. Its dogfood step publishes to the public repository and needs
  the user's explicit go-ahead first.

## 2026-12-16 — task E done

**Done**
- `cli.py`: `specify --repo`; `_sync_quietly` called after the success
  path of all 9 phase commands. Off → no-op (but `--repo` with the opt-in
  off warns that it was ignored). Unlinked + `specify` → create the issue
  (title `<id>: <first line>`, body = block) in `--repo`/`[github] repo`,
  record the link, then reconcile; unlinked otherwise → nothing. Every
  failure is one `warning:` line; exceptions are caught broadly so the
  mirror can never change an exit code.
- `tests/test_issue_autosync.py` (12): creation with `--repo` / default /
  no target / opt-in off / malformed `--repo`; full lifecycle → issue at
  `phase:implement` with checklist and plan comment; `done` closes;
  `gh` absent and failing → every command exit 0 with exactly one
  warning; creation failure → one warning; unlinked feature never synced;
  `verdict` makes no `gh` call. Suite: 163 passed.
- ENGINE.md: `--repo` on `specify`, "Automatic issue sync" subsection.

**Broken, skipped or pending**
- Deviation: a failed *creation* can't be caught up by `gauntlet sync`
  (sync needs a link), so that warning says to open an issue and
  `gauntlet link` it instead of "run `gauntlet sync`". Documented.
- `refine` that exits 1 (markers left) still records its artifact but is
  not synced (sync runs on success paths only).
- `specify --repo X` on a feature already linked elsewhere warns and keeps
  the existing link.

**Current state**
- Phase commands keep linked issues current automatically.

**Next**
- Task F: `specify --from-issue <ref>` with `render_spec_from_issue`.

## 2026-12-16 — task D done

**Done**
- `issues.py`: `plan_comment` (marker line + plan.md once `planned` is
  approved), `is_plan_comment` (marker must be the comment's first line,
  so a human comment quoting it mid-text is not ours); `reconcile` fetches
  comments only when a plan comment is wanted, then creates it or edits
  it in place (`gh api -X PATCH … --input -`).
- `tests/test_issue_plan_comment.py` (5): one comment on first sync,
  edited not duplicated, human comment byte-identical, nothing before
  approval, second sync writes nothing. Suite: 151 passed.
- ENGINE.md: plan-comment bullet in the reconcile rules.

**Broken, skipped or pending**
- An existing plan comment is left in place if the plan later becomes
  unapproved (e.g. re-planned): reconcile only adds/edits, as the spec says.

**Current state**
- Reconcile covers body block, label, plan comment, open/closed.

**Next**
- Task E: `specify --repo`, issue creation, `_sync_quietly` after every
  phase command, one-warning failures that never change exit codes.

## 2026-12-16 — task C done

**Done**
- `issues.py`: `block_content` (spec.md + `## Tasks` mirror once `tasks`
  is approved), `merge_block` (create / append after `---` / replace
  inside / re-append; damaged markers → warning, reuse the last complete
  pair that ends the body or append a fresh one, so the body never grows
  sync after sync), `normalize` (CRLF, trailing whitespace) for the
  comparison; `reconcile` now edits the body first and returns
  `ReconcileResult(writes, warnings)`; `link`/`sync` print the warnings.
- Markers count only alone on their own line: this feature's own spec
  mentions them inside backticks, which would otherwise break its block.
  Content lines that are exactly a marker are backticked.
- Decision beyond the plan: the `## Tasks` mirror keeps each checkbox with
  its bold title only (this repo's task lines wrap mid-sentence, so a
  "whole line" mirror would end mid-sentence). Documented in ENGINE.md.
- `tests/test_issue_block.py` (16). Suite: 146 passed. ENGINE.md: the
  body-block bullet in the reconcile rules.

**Broken, skipped or pending**
- Real GitHub may normalise more than the trailing newline (e.g. trailing
  spaces on lines); the dogfood's "second sync writes nothing" check in G
  is the guard.

**Current state**
- Reconcile covers body block, label and open/closed.

**Next**
- Task D: the plan comment (`<!-- gauntlet:plan -->`), created once and
  edited in place.

## 2026-12-16 — task B done

**Done**
- `config.py`: `github_issues`/`github_repo` from `[github]`, written back
  only when set (round-trips; unlinked configs unchanged).
- `github.py`: `IssueRef`, `parse_ref` (`owner/name#n`, `#n`, `n`),
  `validate_repo`/`default_repo` (lazy: a malformed `[github] repo` fails
  only where it is needed, naming the key), `GhClient` with fully
  targeted calls (`view_issue`, `issue_comments`, `create_issue`,
  `edit_body`, `set_labels`, `ensure_labels` with a per-repo cache and
  phase-label descriptions, `create_comment`, `edit_comment` via
  `gh api -X PATCH … --input -`, `close --reason completed`, `reopen`).
- `state.py`: optional `issue` on `FeatureState` (emitted only when set),
  `feature_for_issue`.
- `issues.py`: `desired_issue` + `reconcile` for the exclusive `phase:*`
  label and open/closed state; returns one line per write.
- `cli.py`: `gauntlet link` (read allowed with opt-in off; reconcile
  failure = warning, link stands) and `gauntlet sync` (exit 1 when off,
  unlinked, or any failure).
- `tests/fake_gh.py`: script + helper; per-repo store, call log, strips
  trailing newlines, refuses untargeted calls (exit 2), can fail or be
  absent; the fixture's PATH excludes the real `gh`.
- Tests: `test_issue_refs.py` (17), `test_issue_sync_cli.py` (17). Suite:
  130 passed. ENGINE.md: `issue` in the state schema, `[github]` table
  with the public-content and fork-permission notes, `link`/`sync` section.
- Demonstrated with the installed CLI against the fake `gh`.

**Broken, skipped or pending**
- `link` reads the issue twice (its own check, then reconcile's read);
  harmless, one extra call.
- Real `gh` not exercised yet: argument shapes are checked only against
  the fake until the dogfood in task G.
- The `.venv`'s `.pth` files keep getting the macOS `hidden` flag back;
  clear it before `uv run` when imports fail.

**Current state**
- Label + open/closed reconcile works for linked features via `link`/`sync`.

**Next**
- Task C: the Gauntlet body block (`block_content`, `merge_block`,
  normalised comparison, `## Tasks` mirror) in `reconcile`.

## 2026-12-16 — task A done

**Done**
- `"done"` appended to `PHASE_ORDER`; `run_done` (+ `unchecked_tasks`) in
  `phases.py`: refuses with no state change when the feature is not in
  `implement` (names `gauntlet approve`), when `tasks.md` is missing or has
  `- [ ]` lines (lists them), or when `run_verdict(root, "ci")` blocks
  (lists the `[BLOCK]` lines); otherwise `phase = "done"`.
- `gauntlet done <feature-id> [--path]` in `cli.py`.
- `docs/ENGINE.md`: phase order with `done`, no artifact entry, the
  `gauntlet done` section incl. the "this repository, current range only"
  limit.
- `tests/test_done.py` (6 tests). Suite: 97 passed.
- DoD demonstrated with the installed CLI on a temp repo (all four cases,
  state byte-identical on refusals).
- `themis.toml`: the temporary `task-diff-sync = "soft"` override removed
  (gate back to hard), as recorded when it was added.

**Broken, skipped or pending**
- No GitHub code yet; `done` does not sync anything (task E adds that).
- Feature `init` now qualifies for `gauntlet done init` (all tasks
  checked) — not run: finishing a feature is the user's call.

**Current state**
- Lifecycle has a terminal `done` phase; works with no `[github]` table.

**Next**
- Task B: config `[github]`, `IssueRef`/`parse_ref`, `issue` on
  `FeatureState`, `GhClient`, `tests/fake_gh.py`, `link` + `sync` for the
  label and open/closed state.
