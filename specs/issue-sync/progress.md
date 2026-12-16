# Progress: issue-sync

Handoff record per `GR-session-handoff`. Read this before starting work on
`issue-sync`; update it after every implemented task.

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
