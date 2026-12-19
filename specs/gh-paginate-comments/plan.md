# Implementation Plan: gh-paginate-comments

**Depends on:** `specs/gh-paginate-comments/spec.md` (must be refined and approved)

## Approach

One change to `GhClient.issue_comments` in `src/gauntlet/github.py`. The
test fake and the flow map follow it.

1. **The call.** Run
   `gh api repos/<repo>/issues/<n>/comments --paginate --jq '.[] | {id, body}'`.
   `gh` applies `--jq` to each page before printing, so the output is
   one compact JSON object per line. That holds whether the `gh` version
   would have merged the pages or printed them back to back. Keep the
   expression in a module constant (`_COMMENT_JQ`), so the code and the
   fake agree on it.
2. **The parse.** A small module-level function,
   `_parse_comment_lines(out: str, command: str) -> list[dict]`. It skips
   blank lines and `json.loads` each remaining line. It requires a dict
   with an `int` `id` and a `str` `body`, and returns
   `{"id": ..., "body": ...}` in output order. Any other line raises
   `GhError`, naming the command and quoting the first 80 characters of
   the line. Empty output returns `[]`.
3. **Errors reach the callers' existing handling.** Because a bad line
   is now a `GhError`, `gauntlet sync` and `gauntlet link`, which catch
   only `GhError`, print their usual warning instead of a traceback. The
   phase commands, which catch `Exception`, behave as before. No change
   to `cli.py` or `issues.py`.
4. **The fake.** `tests/fake_gh.py` answers a comments GET as follows:
   - With `--jq` equal to `_COMMENT_JQ`, it prints one `{id, body}` per
     line, like the real `gh`.
   - Without `--jq`, or with any other expression, it fails with
     "fake gh: unsupported", so a regression to the old call fails the
     tests loudly.
   - `FakeGitHub.corrupt_comments(repo, number)`, a test-side switch,
     makes the next comments GET print a line that is not JSON, so the
     CLI's error path can be exercised.
5. **The map.** In `toth/cli/issue-sync.md`:
   - move the `--paginate` item from Unknowns to Pitfalls, with the
     evidence recorded in the spec and the fixing commit;
   - add a step-5 note that comment-read errors surface as `GhError`;
   - set `verified_at` to the implementation commit's parent, i.e. the
     code it was checked against, following the convention of task F
     of flow-map.

## Architecture fit

- `src/gauntlet/github.py` is **base**. The change adds no import (it
  already imports `json` and defines `GhError`) and no dependency.
- `tests/fake_gh.py` and `tests/test_github_comments.py` (new) are
  tests, outside the layer table.
- No exception to `docs/architecture.md`. `GR-import-layers` is
  unaffected.

## Flows affected

- `toth/cli/issue-sync.md` is **read and changed**: its step 5 (the plan
  comment) calls `GhClient.issue_comments`, and its Unknowns item about
  `--paginate` is resolved by this feature. It is updated in the same
  commit as the code.
- No other flow covers `src/gauntlet/github.py` (`gauntlet toth find`).

## Affected areas

- `src/gauntlet/github.py`: `issue_comments`, plus `_COMMENT_JQ` and
  `_parse_comment_lines`.
- `tests/fake_gh.py`: the comments GET branch, and `corrupt_comments`.
- `tests/test_github_comments.py` (new):
  - the parser on one line, many lines, blank lines and empty output;
  - non-JSON, a non-object, a missing `id` or `body`, and an `id` that
    is not an int, each raising `GhError`;
  - `issue_comments` sending the exact `--paginate --jq` arguments
    (`GhClient.run` monkeypatched);
  - `gauntlet sync` with `corrupt_comments` printing the "was not
    updated" warning, exiting 0, and showing no traceback.
- Existing `tests/test_issue_plan_comment.py`,
  `tests/test_issue_sync_cli.py` and `tests/test_issue_autosync.py`
  must pass unchanged through the new fake.
- `toth/cli/issue-sync.md`, as above.
- `docs/ENGINE.md` names no `gh` arguments for comment reads, so it
  needs no change. Task A confirms this with a grep before committing.

## Risks

- **A `gh` that knows `--paginate` but not `--jq`.** The read fails with
  a `GhError` that names the unknown flag. This was accepted in the
  spec's resolved Open Question.
- **`--jq` output format.** `gh` prints each jq result as compact JSON
  on its own line; strings with newlines are escaped, so a multi-line
  comment body stays on one line. Confirmed on `gh` 2.107 while
  planning: `cli/cli#15383` read with `per_page=2` gave 7 lines, each
  one JSON object with an int `id`, 3 of them bodies with newlines.
  Task A repeats the check through `GhClient.issue_comments`.
- **Comment order.** Today's order is page order, oldest first. The
  `--jq` output keeps it, and `reconcile` only looks for the first plan
  comment, so ordering cannot change which comment is edited unless an
  issue has two plan comments. That case behaves the same as before.
- **The fake drifting from the real `gh`.** The fake only accepts the
  exact `_COMMENT_JQ`, and the demonstration runs the real `gh` once, so
  a mismatch shows up in one of the two.
- **Side effects.** None new. The change is to a read. Writes (post or
  edit the plan comment) depend on it, so a wrong parse could post a
  duplicate plan comment. The parser fails closed with `GhError`
  instead of returning a partial list, so no write happens on a bad
  read.
