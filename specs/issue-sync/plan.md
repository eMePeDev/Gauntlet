# Implementation Plan: issue-sync

**Depends on:** `specs/issue-sync/spec.md` (refined and approved)

**Starts after:** `init`'s self-description task (its slice F), which makes
`docs/ENGINE.md` Gauntlet-owned and hand-editable in `AGENTS.md`.

## Approach

Three new modules with one job each — talk to `gh`, compute what an issue
should look like, and reconcile the two — plus small extensions to
`config.py`, `state.py`, `templates.py`, `phases.py` and `cli.py`. Every
engine-level change ships with the `docs/ENGINE.md` paragraph that
describes it, in the same commit, so the contract never lags the code.

1. **Config** (`src/gauntlet/config.py`, FR1). `GauntletConfig` gains
   `github_issues: bool = False` and `github_repo: str | None = None`,
   loaded from `[github] issues` / `[github] repo`; `save` writes the
   `[github]` table back so it round-trips. `[github] repo`, when set, is
   validated against `^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$`; a malformed value
   raises `GithubConfigError` naming the key wherever it is needed.

2. **Issue references** (`src/gauntlet/github.py`, FR4). `IssueRef(repo,
   number)` and `parse_ref(text, default_repo) -> IssueRef`, accepting
   `<owner>/<name>#<n>`, `#<n>` and `<n>`; the short forms need the
   default and fail with a message naming `[github] repo` without it. A
   `--repo` value goes through the same `<owner>/<name>` validation.
   There is deliberately no code path that derives a repository from git
   remotes.

3. **State** (`src/gauntlet/state.py`, FR2).
   - `FeatureState.issue: IssueRef | None = None`, serialised as
     `{"repo": …, "number": …}` and emitted only when set, so existing
     `core/state.json` files do not churn on their next save.
   - `ProjectState.feature_for_issue(ref) -> str | None`, used by `link`
     and `--from-issue` to refuse an issue already linked elsewhere.
   - `PHASE_ORDER` gains `"done"` after `"implement"`. `done`'s
     precondition is checked directly as `feature.phase == "implement"`,
     not through `can_start`, because `implement` never gets an artifact
     entry and `can_start` asks whether the previous *artifact* is
     approved.

4. **`gauntlet done`** (`src/gauntlet/phases.py` + `cli.py`, FR7).
   `run_done(root, feature_id) -> DoneResult` refuses (no state change)
   when the feature is not in `implement`, when `specs/<id>/tasks.md` is
   missing or still has a `- [ ]` line (listing them), or when
   `run_verdict(root, "ci")` is not `verdict_passed` (listing the blocking
   gates via `format_human`'s lines). On success: `feature.phase = "done"`
   and save. Independent of GitHub, so it is the first slice.

5. **`gh` transport** (`github.py`, FR3). A `GhClient` whose single
   `run(args, stdin=None) -> str` runs `gh` with `cwd=root`, returns
   stdout, and raises `GhError(message)` when the binary is missing
   (`FileNotFoundError`) or exits non-zero (stderr in the message). Every
   helper takes an `IssueRef` (or a repo) and builds a fully targeted
   call — `--repo <owner>/<name>` on `gh issue`/`gh label`,
   `repos/<owner>/<name>/…` paths on `gh api`, never the `{owner}/{repo}`
   placeholders — since `gh` silently prefers a remote named `upstream`
   when it has to guess:
   - `view_issue(ref)` → `gh issue view N --repo R --json number,title,state,body,labels`;
   - `issue_comments(ref)` → `gh api repos/R/issues/N/comments` (numeric
     comment ids and bodies);
   - `create_issue(repo, title, body)` → `gh issue create --repo R
     --title … --body-file -`, parsing the number from the printed URL;
   - `edit_body`, `set_labels(add, remove)` (`gh issue edit --repo R`),
     `ensure_labels(repo, names)` (`gh label list --repo R --json name`
     once per repository per run, then `gh label create --repo R` only
     for missing ones), `create_comment`, `edit_comment(repo, id, body)`
     (`gh api -X PATCH repos/R/issues/comments/ID`), `close(ref)`
     (`--reason completed`), `reopen(ref)`.
   No token handling anywhere: `gh` owns authentication. Reads go through
   the same client; the opt-in check (FR1) sits in the callers, so
   `--from-issue` and `link` can read while every write path first
   asserts `github_issues`.

6. **Spec template for imports** (`src/gauntlet/templates.py`).
   `render_spec_from_issue(feature_id, ref, title, body)` returns the
   standard spec shape with the issue title as the Summary followed by
   `Imported from <owner>/<name>#<n>.`, a `## Source issue` section
   holding the original body as a blockquote (each line prefixed with
   `> `, so the issue's own headings and checkboxes cannot be mistaken for
   spec sections or tasks), and the other four sections carrying their
   usual clarification markers. `docs/ENGINE.md`'s `specify` section
   documents this variant next to the standard template.

7. **The Gauntlet block** (`src/gauntlet/issues.py`, FR5, pure functions).
   - `block_content(root, feature)` = `spec.md`, plus — once `tasks` is
     approved — `## Tasks` with every `- [ ]`/`- [x]` line of `tasks.md`.
   - `merge_block(existing_body, content) -> str`: wraps `content` in
     `<!-- gauntlet:start -->` / `<!-- gauntlet:end -->`; if `existing_body`
     already has the markers, replaces only what is between them; if not,
     returns `existing_body` + `\n\n---\n\n` + the block (or just the block
     when `existing_body` is empty). Text outside the markers is returned
     byte-for-byte.
   - Comparisons use a normalised form (`\r\n` → `\n`, trailing whitespace
     stripped): GitHub drops the trailing newline it is given — issue
     #1's body is the spec minus its final `\n` — so comparing raw text
     would rewrite every body on every sync.

8. **Reconcile** (`issues.py`, FR6). `desired_issue(root, feature)`
   yields the label (`phase:<feature.phase>`), block content, plan
   comment (`<!-- gauntlet:plan -->` + `plan.md` once `planned` is
   approved, else none) and `closed = feature.phase == "done"`.
   `reconcile(client, root, feature_id) -> list[str]` reads the issue
   once, diffs it against `desired_issue`, and sends only the writes that
   differ: label swap (add the phase label, remove every other `phase:*`,
   never touch other labels), body edit via `merge_block`, plan comment
   create-or-edit (found by its marker, so never duplicated), close or
   reopen. Returns a line per write; an already-reconciled issue returns
   `[]` and makes no write call — that is the idempotency test.

9. **CLI** (`src/gauntlet/cli.py`).
   - `specify` gains `--repo <owner>/<name>` and `--from-issue <ref>`
     (mutually exclusive with the description argument). `--from-issue`
     resolves the ref, refuses when `spec.md` exists, when the issue is
     unreadable or when `feature_for_issue` finds another feature, then
     writes the imported spec (step 6), records the `specify` artifact and
     the link, and — opt-in permitting — appends the Gauntlet block.
   - `link <feature-id> <ref> [--path]`: exit 1 when the feature is not
     in state, the ref does not resolve, the issue cannot be read, or it
     is linked to another feature; otherwise record the link, save, and
     reconcile if the opt-in is on (otherwise say the link was recorded
     but nothing was written).
   - `sync [<feature-id>] [--path]`: exit 1 with the opt-in off;
     reconciles one or every linked feature, each against its own
     repository, prints each write, exits 1 naming the feature, its
     repository and `gh`'s error on any failure.
   - **Auto-sync** (FR8): after `specify`, `refine`, `refined`, `plan`,
     `planned`, `tasks`, `approve`, `implement` and `done` succeed, a
     `_sync_quietly(root, feature_id)` helper — a no-op when the opt-in is
     off — reconciles a linked feature. For `specify` on an unlinked
     feature it first resolves the target (`--repo`, else `[github]
     repo`, else a warning that no issue was created), creates the issue
     (title `<feature-id>: <first line of the description>`, or just
     `<feature-id>`) with a body that is only the block, and records the
     link. Any `GhError` or `GithubConfigError` becomes one stderr warning
     ending in "run `gauntlet sync <feature-id>` to catch up"; the
     command's own exit code never changes (FR9). Kept in the CLI layer so
     `phases.py` stays free of network effects.
   - `verdict` and the git hooks are untouched: no GitHub call there.

10. **Contract and wrappers** (FR10). `docs/ENGINE.md` gains: the
    optional `issue` object in the state schema; `done` in the phase order
    with its command; the `[github]` table in the `themis.toml` schema,
    with the public-content consequence spelled out; the `--repo` /
    `--from-issue` options and the imported-spec template under
    `specify`; and a `link`/`sync` section stating opt-in, explicit
    targets, the Gauntlet block, reconcile semantics and exit codes. The
    `gauntlet-specify` and `gauntlet-implement` wrappers (in
    `src/gauntlet/scaffold/`, refreshed into the repo with `gauntlet
    init`) mention `--repo`/`--from-issue`, `gauntlet sync` after
    checking off tasks, and `gauntlet done` once all are checked.

11. **Tests** (FR11). `tests/fake_gh.py`: a small fake GitHub — a Python
    script installed as `gh` at the front of `PATH` by a fixture (plus a
    `gh.cmd` shim on Windows), backed by a JSON file in the temp dir that
    holds issues, labels and comments **per repository**, appending every
    invocation to a log. It implements only the subcommands listed in
    step 5, strips the trailing newline of bodies like GitHub does, can be
    told to fail or to be absent, and **rejects any call that does not
    name its target** (an `issue`/`label` command without `--repo`, or a
    `gh api` path without an explicit `repos/<owner>/<name>/`) with a
    non-zero exit, so FR3 is enforced by every test rather than by one.
    Tests assert, from the log, that no write call happens with the
    opt-in off and that each feature's calls only touch its own
    repository. Unit tests cover `parse_ref`, `merge_block` (create,
    append below existing text, replace inside markers, re-append after
    deletion, outside text byte-identical) and `render_spec_from_issue`
    without any `gh`.

12. **Dogfood.** With the user's explicit go-ahead at that point (it
    publishes to the public repository): set `[github] issues = true` and
    `repo = "eMePeDev/Gauntlet"` in this repo's `themis.toml`, run
    `gauntlet link init eMePeDev/Gauntlet#1` and `gauntlet sync init`.
    Issue #1's current body is a manual copy of the spec with no markers,
    so the first sync *appends* the Gauntlet block below it, as FR5
    requires for an issue Gauntlet did not create; the old copy above
    the rule is then removed by hand on GitHub (it is user-owned text, so
    Gauntlet never deletes it). Confirm the `phase:*` label, the block,
    and that a second `sync` reports no writes.

### Suggested task slices (for `gauntlet tasks issue-sync`)

- **A** — `done` phase (steps 3 partial, 4, its ENGINE.md paragraph,
  tests): usable with GitHub sync off.
- **B** — config, issue references, the `issue` state object, transport,
  fake `gh`, and `link` + `sync` reconciling label and open/closed state
  (steps 1, 2, 3, 5, 8 partial, 9 partial).
- **C** — the Gauntlet block with the task checklist (steps 7, 8 body).
- **D** — plan comment create-or-edit (step 8 plan comment).
- **E** — auto-sync after phase commands, `specify --repo` issue
  creation, warnings that never change exit codes (step 9 auto-sync).
- **F** — `specify --from-issue` with the imported-spec template (steps
  6, 9 `--from-issue`).
- **G** — ENGINE.md `link`/`sync`/`[github]` sections, wrappers, and the
  dogfood on issue #1 (steps 10, 12).

## Affected areas

- New: `src/gauntlet/github.py`, `src/gauntlet/issues.py`,
  `tests/fake_gh.py`, `tests/test_done.py`, `tests/test_issue_refs.py`,
  `tests/test_issue_block.py`, `tests/test_issue_sync_cli.py`,
  `tests/test_specify_from_issue.py`.
- Changed: `src/gauntlet/config.py` (`[github]`), `state.py` (`issue`
  object, `feature_for_issue`, `done` in `PHASE_ORDER`), `templates.py`
  (`render_spec_from_issue`), `phases.py` (`run_done`, import variant of
  `run_specify`), `cli.py` (`specify` options, `done`, `link`, `sync`,
  auto-sync), `docs/ENGINE.md`, the `gauntlet-specify` and
  `gauntlet-implement` wrappers in the scaffold (and their refreshed
  copies in `.claude/commands/`), `tests/test_config.py`.
- Untouched: `gates.py`, `verdict.py`, `rules.py`, the git hooks, every
  existing phase's behaviour and output when the opt-in is off and no new
  option is used.

## Risks

- **Overwriting what people wrote in an issue.** The block markers are
  the only thing that separates Gauntlet's text from everyone else's.
  `merge_block` is pure and unit-tested for byte-identical outside text;
  if the markers are malformed (one missing, or duplicated by a careless
  edit), sync must not guess: it warns, appends a fresh block, and leaves
  the damaged text for a person to clean up.
- **Acting on the wrong repository.** `gh` infers its target from git
  remotes and, with several of them, silently picks `upstream` (verified
  on 2026-12-16 with a throwaway checkout). Mitigated by storing the
  repository per feature (step 3), building every call with an explicit
  target (step 5), and the fake `gh` refusing any untargeted call
  (step 11). `gh repo set-default` is not relied on: it is per-clone
  state nobody versions.
- **Write permission in another repository.** A feature whose issue
  lives in another repository needs `gh` write access there; fork
  contributors usually lack triage rights upstream. Both surface as the
  standard warning (`sync` exits 1 naming the repository), and a
  maintainer's next sync catches the issue up. ENGINE.md says so next to
  the `[github]` table.
- **`done` does not see the other repository's code.** When the work is
  implemented elsewhere, `done` checks the tasks and runs the verdict on
  this repository only (spec Out of Scope); ENGINE.md states that limit
  plainly so `phase:done` on the issue is not read as "the other
  repository's build passed".
- **Imported issue text shaping the spec badly.** An issue body full of
  headings or checkboxes could look like spec sections or tasks; quoting
  it under `## Source issue` (step 6) keeps it inert, and the
  clarification markers force a real spec to be written before `refined`.
- **Bodies that never compare equal.** GitHub drops a body's trailing
  newline (observed on issue #1) and may convert line endings.
  Normalising before comparing (step 7) and the second-sync-writes-nothing
  test are the guard; if real GitHub rewrites more, widen the
  normalisation rather than accepting a write on every sync.
- **Public content.** Each sync publishes the spec, plan and task list to
  the feature's repository. Default off (FR1) and the dogfood step asks
  before enabling it here.
- **Slower phase commands.** A linked feature adds a few `gh` round trips
  (one read, 0–4 writes) to each phase command. Acceptable for an opt-in
  feature; nothing runs on commit or push.
- **`done`'s verdict can pass trivially.** `--stage ci` diffs
  `@{u}...HEAD`, so with nothing unpushed most gates have no changes to
  judge; the guarantee is "no blocking gate on the current range", plus
  every task checked. ENGINE.md says so instead of implying a full
  re-audit.
- **Phase label reads one step ahead.** `phase:<feature.phase>` follows
  the *generated* phase (`refined` leaves the feature in `planned`, since
  it generates the plan). Correct per ENGINE.md's definition of
  `feature.phase`; label descriptions created by `ensure_labels` spell
  out what each means.
- **Fake `gh` drifting from the real one.** The fake only covers the
  calls in step 5; the dogfood on issue #1 is the end-to-end check that
  the real `gh` accepts the same arguments.
