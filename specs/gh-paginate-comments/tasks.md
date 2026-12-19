# Tasks: gh-paginate-comments

Generated from `specs/gh-paginate-comments/plan.md`. Check off tasks as you
implement them — `gauntlet verdict` checks these boxes against your diff.

One task, because the plan requires the flow document to change in the
same commit as the code. Run it through the `task-loop` skill.

- [x] **A — Read issue comments one JSON object per line.**
      - **`src/gauntlet/github.py`.** Add the constant `_COMMENT_JQ`, the
        string `.[] | {id, body}`. Add
        `_parse_comment_lines(out, command)`:
        - blank lines are skipped and empty output gives `[]`;
        - each remaining line must be a JSON object with an int `id` and
          a str `body`;
        - anything else raises `GhError`, naming the command and quoting
          the first 80 characters of the line.

        `GhClient.issue_comments` calls `gh api …/comments --paginate
        --jq _COMMENT_JQ` and returns the parsed list. Do not pass
        `--slurp`.
      - **`tests/fake_gh.py`.** The comments GET prints one `{id, body}`
        per line when `--jq` equals the expression, and fails with
        "fake gh: unsupported" otherwise. It gains a
        `FakeGitHub.corrupt_comments(repo, number)` switch that makes
        that issue's comments GET print a non-JSON line.
      - **`tests/test_github_comments.py`** (new) covers:
        - the parser on one line, several lines, blank lines and empty
          output;
        - `GhError`, never `JSONDecodeError` or `KeyError`, for each of:
          non-JSON, a non-object, a missing `id`, a missing `body`, and
          a non-int `id`;
        - `issue_comments` sending exactly `api
          repos/<repo>/issues/<n>/comments --paginate --jq '.[] | {id,
          body}'` (`GhClient.run` monkeypatched);
        - `gauntlet sync` on a planned feature after `corrupt_comments`:
          it prints "was not updated", exits 0 and shows no
          `Traceback`.
      - **`toth/cli/issue-sync.md`.**
        - The `--paginate` item leaves Unknowns. It becomes a Pitfall
          with the evidence in the spec and this task's commit.
        - Step 5 says comment-read errors surface as `GhError`.
        - `verified_at` is set to this commit's parent.
      - **`docs/ENGINE.md`.** Grep it for the comment-read arguments and
        update it only if it names them.

      **DoD:**
      - The full suite passes, including
        `tests/test_issue_plan_comment.py`,
        `tests/test_issue_sync_cli.py` and
        `tests/test_issue_autosync.py`, unchanged.
      - The real `gh` (read-only) returns the same comments through
        `GhClient.issue_comments` as before: `cli/cli#14964` returns
        161 comments with 161 distinct ids, and `cli/cli#15383` returns
        7, of which the bodies with newlines come back intact.
      - `gauntlet sync gh-paginate-comments` on this repo reports issue
        #6 up to date: the plan comment is found and not duplicated.
      - `gauntlet verdict --stage precommit` shows `GR-toth-freshness`
        and `GR-toth-references` passing.
