# Progress: gh-paginate-comments

Handoff record (`GR-session-handoff`): newest entry first.

## 2026-12-19 — task A done

**Done**
- `src/gauntlet/github.py`:
  - `GhClient.issue_comments` now calls `gh api …/comments --paginate --jq '.[] | {id, body}'` (`_COMMENT_JQ`);
  - the new `_parse_comment_lines` reads one object per line and raises `GhError` on any bad line, quoting at most 80 characters.
- `tests/fake_gh.py`:
  - serves only that exact call, one object per line;
  - gains `FakeGitHub.corrupt_comments`.
- `tests/test_github_comments.py` (new, 19 tests).
- `toth/cli/issue-sync.md`:
  - the `--paginate` Unknown became a Pitfall;
  - step 5 describes the per-line read;
  - the new test was added to `tests`;
  - `verified_at` was moved to this commit's parent.
- `docs/ENGINE.md` names no comment-read arguments (grep), so it is unchanged.

**DoD shown**
- The full suite passes: 337 tests. `test_issue_plan_comment.py`, `test_issue_sync_cli.py` and `test_issue_autosync.py` are unchanged.
- The real `gh` 2.107, read-only, through `GhClient.issue_comments`:
  - `cli/cli#14964` returns 161 comments with 161 distinct ids;
  - `cli/cli#15383` returns 7, three of them with multi-line bodies, identical to the raw API bodies.
- `gauntlet sync gh-paginate-comments` reports `eMePeDev/Gauntlet#6: up to date`. The issue still has exactly 1 comment, the plan comment, so nothing was duplicated.

**Broken, skipped or pending**
- Deviation from the spec and task wording: `gauntlet sync` reports an unreadable comment line as `error: …` and exits 1. That is its existing `GhError` handling, not "was not updated" with exit 0, which is `gauntlet link`'s wording. Both cases are tested as the code behaves, and neither ends in a traceback.
- Not confirmed: which `gh` release added `--jq`, and which one started merging pages. Per the spec's resolved Open Question, a `gh` without `--jq` fails with `GhError`.

**Current state**
- All tasks are checked. The feature is ready for `gauntlet done` (the user's call).

**Next**
- `gauntlet done gh-paginate-comments` when the user approves.
