---
module: cli
flow: issue-sync
covers:
  - "src/gauntlet/cli.py"
  - "src/gauntlet/issues.py"
  - "src/gauntlet/github.py"
  - "src/gauntlet/config.py"
  - "src/gauntlet/state.py"
verified_at: abb89a45da3bd1ba5d6fc8dc860dee5819754ddc
tests:
  - "tests/test_issue_autosync.py"
  - "tests/test_issue_block.py"
  - "tests/test_issue_plan_comment.py"
  - "tests/test_issue_sync_cli.py"
  - "tests/test_issue_refs.py"
  - "tests/test_github_comments.py"
---
# Flow: Issue sync after a phase command

## Purpose

After every phase command (`specify` through `done`), mirror the
feature's state on its GitHub issue: the spec (and, once tasks are
approved, the task checklist) in a Gauntlet-owned block of the issue
body, one `phase:<phase>` label, the approved plan as one comment, and
the issue closed when the feature is `done`. It is a mirror: it never
changes the phase command's exit code, and with `[github] issues` off it
does nothing.

## Entry point

Each phase command in `src/gauntlet/cli.py::specify`,
`src/gauntlet/cli.py::refine`, `src/gauntlet/cli.py::refined`,
`src/gauntlet/cli.py::plan`, `src/gauntlet/cli.py::planned`,
`src/gauntlet/cli.py::tasks`, `src/gauntlet/cli.py::approve`,
`src/gauntlet/cli.py::implement`, `src/gauntlet/cli.py::reapprove` and
`src/gauntlet/cli.py::done` calls
`src/gauntlet/cli.py::_sync_quietly` as its last step, after its own work
is saved (`specify` passes `create=True`, its `--repo` and the
description; `specify --from-issue` reaches it through
`src/gauntlet/cli.py::_specify_from_issue`). `gauntlet sync` and
`gauntlet link` reach the same reconcile step directly
(`src/gauntlet/cli.py::sync`, `src/gauntlet/cli.py::link`), but report
failures as errors with exit 1 instead of warnings.

## Steps

1. Load the config; with `[github] issues` off, return — warning only
   when `--repo` was given — `src/gauntlet/config.py::GauntletConfig.load`,
   `src/gauntlet/cli.py::_sync_quietly`.
2. Load the state and the feature; an unknown feature returns silently —
   `src/gauntlet/state.py::ProjectState.load`.
3. If the feature has no `issue` and this is not `specify`, return: only
   `specify` creates issues.
4. On `specify` for an unlinked feature, resolve the target repository:
   `--repo` validated, else `[github] repo`; none or invalid → one
   warning, return — `src/gauntlet/github.py::validate_repo`,
   `src/gauntlet/github.py::default_repo`.
5. Create the issue with the title `<feature-id>: <first line of the
   description>` and the rendered block as body, record the link in
   state and save, print `Created <owner>/<name>#<n>` —
   `src/gauntlet/issues.py::block_content`,
   `src/gauntlet/issues.py::render_block`,
   `src/gauntlet/github.py::GhClient.create_issue`,
   `src/gauntlet/state.py::ProjectState.save`. A failure warns with how to
   `gauntlet link` an issue by hand, and returns.
6. A linked feature given a different `--repo` warns that it was ignored.
7. Reconcile — `src/gauntlet/issues.py::reconcile`:
   1. compute the desired issue: label from the phase, closed iff phase
      is `done`, the block content, the plan comment —
      `src/gauntlet/issues.py::desired_issue`;
   2. read the issue once (number, title, state, body, labels) —
      `src/gauntlet/github.py::GhClient.view_issue`;
   3. body: put the block between whole-line markers, keeping all text
      outside them; write only if the normalized body differs —
      `src/gauntlet/issues.py::merge_block`,
      `src/gauntlet/issues.py::normalize`,
      `src/gauntlet/github.py::GhClient.edit_body`;
   4. label: create the `phase:<phase>` label in the repository if
      missing, add it and remove every other `phase:` label —
      `src/gauntlet/github.py::GhClient.ensure_labels`,
      `src/gauntlet/github.py::GhClient.set_labels`;
   5. plan comment, once `planned` is approved: post it, or edit the
      existing comment whose first line is the plan marker when it
      differs — `src/gauntlet/issues.py::plan_comment`,
      `src/gauntlet/issues.py::is_plan_comment`,
      `src/gauntlet/github.py::GhClient.issue_comments`,
      `src/gauntlet/github.py::GhClient.create_comment`,
      `src/gauntlet/github.py::GhClient.edit_comment`. The comments are
      read with `gh api … --paginate --jq '.[] | {id, body}'`, one JSON
      object per line, parsed by
      `src/gauntlet/github.py::_parse_comment_lines`; any unreadable
      line raises `GhError`, so no write happens after a bad read;
   6. open/closed: close as completed when `done`, reopen otherwise —
      `src/gauntlet/github.py::GhClient.close`,
      `src/gauntlet/github.py::GhClient.reopen`.
8. Print one line per write sent and one `warning:` per reconcile
   warning; any exception from reconcile becomes one warning ending "run
   `gauntlet sync <feature-id>` to catch up".

## Diagram

```mermaid
sequenceDiagram
    participant Phase as phase command (cli)
    participant Sync as cli._sync_quietly
    participant Issues as issues.reconcile
    participant Gh as github.GhClient
    participant GitHub
    Phase->>Phase: do the phase's work, save state
    Phase->>Sync: feature_id (create, --repo on specify)
    Sync->>Sync: [github] issues off? return
    alt specify and not linked
        Sync->>Gh: create_issue(target, title, block)
        Gh->>GitHub: gh issue create --repo
        Sync->>Sync: record issue in core/state.json
    end
    Sync->>Issues: reconcile(feature)
    Issues->>Gh: view_issue
    Gh->>GitHub: gh issue view --json
    Issues->>Gh: edit_body / ensure_labels + set_labels
    Issues->>Gh: issue_comments, create_comment / edit_comment
    Issues->>Gh: close / reopen
    Gh->>GitHub: gh issue edit / label create / api / close / reopen
    Issues-->>Sync: writes, warnings
    Sync-->>Phase: printed lines; exit code unchanged
```

```mermaid
flowchart TD
    A[phase command done] --> B{github issues on?}
    B -- no --> Z[return]
    B -- yes --> C{feature linked?}
    C -- no --> D{specify?}
    D -- no --> Z
    D -- yes --> E{target repo?}
    E -- none or invalid --> W[warning] --> Z
    E -- yes --> F[create issue, save link]
    F --> R[reconcile]
    C -- yes --> R
    R -- exception --> W
    R --> P[print writes and warnings]
```

## State and data

| Reads / writes | What | Where |
|---|---|---|
| reads | `issues`, `repo` | `themis.toml` `[github]` |
| reads | the feature's phase, artifacts (`planned`, `tasks` approved), `issue` | `core/state.json` |
| writes | the feature's `issue` (`repo`, `number`) after creating one | `core/state.json` |
| reads | the spec; the task list once `tasks` is approved; the plan once `planned` is approved | `specs/<feature-id>/spec.md`, `tasks.md`, `plan.md` |
| reads | body, labels, state, comments | the GitHub issue |
| reads | the repository's label names (cached per run) | GitHub labels |

## Side effects

| Category | Effect | Reversible |
|---|---|---|
| external-service | creates an issue in the target repository (on `specify`) | partly: it can be closed or deleted by hand, but it was public meanwhile |
| external-service | rewrites the Gauntlet block of the issue body | yes: the next sync rewrites it from the repository; text outside the block is never touched |
| external-service | creates a `phase:<phase>` label in the repository | yes, by deleting the label |
| external-service | adds the phase label, removes other `phase:` labels | yes: the next sync sets them from the phase |
| external-service | posts or edits the plan comment | partly: editing is undone by the next sync; a posted comment stays until deleted |
| external-service | closes (`done`) or reopens the issue | yes: the next sync follows the phase |
| filesystem | saves `core/state.json` with the new link | yes, by hand or `gauntlet link` |
| process | runs `gh` with every call targeted (`--repo` or `repos/<owner>/<name>`) | not applicable |

## Invariants

- The mirror never changes a phase command's exit code: every failure in
  `_sync_quietly` becomes exactly one warning.
- With `[github] issues` off, nothing calls `gh`.
- Every `gh` call names its repository explicitly; nothing relies on the
  current directory's remote.
- Text outside the whole-line `<!-- gauntlet:start -->` /
  `<!-- gauntlet:end -->` markers is never changed; a content line that
  is exactly a marker is backticked, so documents cannot break their own
  block.
- Reconcile is idempotent: a second run with nothing changed sends no
  write.
- One phase label at a time; one plan comment, found by its first-line
  marker.
- Only `specify` creates issues; every other command updates a linked
  issue or does nothing.

## Pitfalls

- A document that mentions the block markers (this feature's own spec
  did, in backticks) would open or close the block mid-body; markers now
  count only alone on their own line, and content lines that are exactly
  a marker are backticked — fixed in `1a8b83f`.
- GitHub drops trailing newlines and may send CRLF, so a naive body
  comparison rewrites the body on every sync; bodies are compared after
  `normalize` — fixed in `1a8b83f`.
- A fine-grained token with read-only issue access fails every write
  with a permission error; the lifecycle goes on with a warning and the
  next sync catches up once the token can write (seen while dogfooding
  issue-sync; no code change).
- `gh api --paginate` output depends on the `gh` version: `gh` 2.107
  merges the pages of an array endpoint into one array (confirmed on
  `cli/cli#14964`, 161 comments over 6 pages), while older releases
  printed one array per page back to back, which a single `json.loads`
  rejects. Comments are now read with `--jq` applied per page, one
  object per line, so the version does not matter; `--slurp` is avoided
  because older releases reject it. A bad line is a `GhError`, which
  `gauntlet sync` reports as `error:` (exit 1) and `gauntlet link` as a
  warning — fixed by feature `gh-paginate-comments` (see
  `specs/gh-paginate-comments/spec.md`).
- Issue bodies, labels and comments are public in a public repository:
  run the `public-push-check` skill before linking a feature or turning
  sync on.

## Unknowns

- Whether GitHub normalizes bodies in ways beyond trailing newlines and
  CRLF (for example trailing spaces on lines); the "second sync writes
  nothing" check has held on real issues so far.
- `ensure_labels` lists at most 1000 labels; behaviour in a repository
  with more is not confirmed.
- Two syncs of the same feature at the same time (two sessions) are not
  coordinated; the outcome of the race is not confirmed.
