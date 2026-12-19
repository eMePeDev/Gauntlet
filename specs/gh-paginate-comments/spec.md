# Feature Specification: gh-paginate-comments

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

`GhClient.issue_comments` (`src/gauntlet/github.py`) reads an issue's
comments with `gh api repos/<repo>/issues/<n>/comments --paginate` and
parses the whole output with one `json.loads`. That works only if `gh`
merges every page into a single JSON array. The `gh` installed here
(2.107.0) does. Older `gh` releases printed one array per page, back to
back (`[...][...]`), and `json.loads` rejects that output. The sync then
fails on every issue with more than 30 comments, which is one page.

This feature reads the comments one JSON object per line, through
`gh api --paginate --jq '.[] | {id, body}'`. The output then has no page
boundaries, whatever the `gh` version.

It also makes unreadable `gh` output fail as `GhError`, the error every
caller already handles, instead of `json.JSONDecodeError`. Today
`gauntlet sync` and `gauntlet link` catch only `GhError`, so a parse
error there ends in a traceback.

Investigation (2026-12-18, `gh` 2.107.0, read-only calls on public
issues):

- `cli/cli#15383`: 7 comments, read with `per_page=2` (4 pages). Plain
  `--paginate` gave one valid array of 7. `--paginate --slurp` gave the
  pages `[2, 2, 2, 1]`.
- `cli/cli#14964`: 161 comments (6 pages of 30). The current
  `GhClient.issue_comments` returned all 161, with 161 distinct ids.

So the bug cannot be reproduced on this machine today. It is a
portability defect for machines that have an older `gh`.

Flow consulted: `toth/cli/issue-sync.md`, verified at `777c155`. No
commit since then touches the files it covers. Its step 5, the plan
comment, is the only caller (`src/gauntlet/issues.py::reconcile`), and
the map lists this exact question under Unknowns.

## User Scenarios

- A maintainer whose machine has an older `gh` runs `gauntlet planned`
  (or `gauntlet sync`) on a feature whose issue has more than 30
  comments. The plan comment is found and edited in place, or posted
  once, exactly as on a machine with a current `gh`. Today the sync
  stops with a JSON parse error.
- A maintainer with a current `gh` sees no change in behaviour.
- If `gh` prints something that is not the expected per-line JSON,
  `gauntlet sync` and `gauntlet link` print their usual
  "was not updated … run `gauntlet sync` to catch up" warning, naming
  the problem. They do not end in a Python traceback.

## Functional Requirements

1. `GhClient.issue_comments` calls
   `gh api repos/<repo>/issues/<n>/comments --paginate --jq '.[] | {id, body}'`.
   It does not pass `--slurp`, because older `gh` releases reject that
   flag.
2. It parses each non-empty output line as one JSON object and returns
   `[{"id": <int>, "body": <str>}, ...]` in output order, the same shape
   and order it returns today. Empty output means an issue with no
   comments and returns `[]`.
3. A line that is not a JSON object with an `id` and a `body` raises
   `GhError`. The message names the command and quotes a short prefix
   of the bad line. It never raises `json.JSONDecodeError` or
   `KeyError`.
4. The results are the same whether `gh` merges pages or prints them
   back to back, because `--jq` runs on each page separately. A test
   proves this with a fake `gh` that answers a comments call with
   several pages.
5. `tests/fake_gh.py` accepts the new call shape, that is `--paginate`
   with `--jq`, and prints one comment per line. Existing tests keep
   passing.
6. `toth/cli/issue-sync.md` is updated in the same commit as the code.
   The `--paginate` item leaves Unknowns. It becomes a Pitfall that
   records what was confirmed (above) and the commit that fixed it.
   `verified_at` moves to that commit.

## Out of Scope

- Other `gh` calls. `view_issue` and `label list` return a single JSON
  document without pagination. The `label list --limit 1000` ceiling
  (repositories with more than 1000 labels) is a separate unknown in
  the map and stays there.
- Declaring or checking a minimum `gh` version.
- Changing how the plan comment is identified, compared or written.
- The other unknowns in `toth/cli/issue-sync.md` (body normalization
  beyond CRLF and trailing newlines, concurrent syncs).

## Open Questions

- Gauntlet declares no minimum `gh` version, and this investigation did
  not confirm which release added `gh api --jq`. The flag has existed far
  longer than `--slurp`, which is why this spec uses it. Is it acceptable
  that a `gh` too old to know `--jq` fails with `GhError` naming the
  unknown flag? **Resolved (user, 2026-12-19): yes.** The sync never
  breaks the lifecycle, and choosing a supported minimum is a separate
  decision.
