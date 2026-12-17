# Progress: plugins

Handoff record per `GR-session-handoff`. Read this before starting work on
`plugins`; update it after every implemented task.

## 2026-12-17 — task A done

**Done**
- `src/gauntlet/plugins.py`: `Plugin` catalogue `PLUGINS` (the only home
  of the pins: cartographer @ `a62d169…` SHA, claude-mem @ `v17.13.0`,
  headroom @ `v0.46.0`), `enabled_id`, `marketplace_source` (`ref` = pin,
  confirmed in Claude Code's marketplace-reference docs), `selected`, and
  `merge_claude_settings`, which replaces `merge_rtk_session_hook`: one
  read, at most one write, one report line for `.claude/settings.json`.
- `config.py`: `[claude] plugins` (`None` = all three; saved only when
  set; a non-list value raises `ValueError`). `apply_scaffold` reads it and
  turns an unreadable `themis.toml` into a warning with no plugin declared.
- `docs/ENGINE.md`: merge rules, pin table, `[claude]` in the schema.
- `tests/test_plugins_settings.py` (16 tests). The rtk tests in
  `tests/test_init_claude.py` pass untouched. Suite: 189 passed.
- DoD run for real in a scratch git repo: `gauntlet init` declared the
  three marketplaces with their `ref` and enabled the three plugins; the
  second run reported `unchanged`; `[claude] plugins = ["headroom",
  "nope"]` declared only headroom and warned about `nope`.

**Broken, skipped or pending**
- Nothing installs yet (task B); `init` was not run on this repo (task C).
- This Mac's Claude Code is 2.1.273: cartographer's SHA pin needs 2.1.324.
- The git index holds another session's staged `agent-skills` work; this
  feature's commits are built from a temporary index so they never carry
  it.

**Current state**
- `plugins` in `implement`, task A checked; issue eMePeDev/Gauntlet#3.

**Next**
- Task B: `claude plugin install … --scope project`, runtimes (node, bun,
  headroom), `--no-deps`, behind an injectable runner.
