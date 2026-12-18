# Progress: plugins

Handoff record per `GR-session-handoff`. Read this before starting work on
`plugins`; update it after every implemented task.

## 2026-12-18 — cartographer verified

**Done**
- cartographer 1.4.0 turned up installed at project scope, its marketplace
  checked out at the pinned commit `a62d169…`, before the CLI update — so
  the Claude Code that registered it (the desktop app's) already handled a
  commit `ref`; the `claude` CLI on PATH was the 2.1.273 one.
- `claude update`: 2.1.273 → 2.1.352. `gauntlet init` on this repo then
  reported all six dependencies `present`, no warning (the 2.1.324 one is
  gone), no install call, `git status` clean.

**Broken, skipped or pending**
- Still only exercised by the fake runner: Node via nvm, the Windows
  commands, re-registering a marketplace at an older pin.

**Current state**
- `plugins` is `done` (`gauntlet done plugins`, the user's call); issue
  eMePeDev/Gauntlet#3 closed as completed with `phase:done`.
  `task-diff-sync` is hard again (agent-skills' dd43cda).

**Next**
- Nothing for this feature. Exercise nvm/Windows for real when a machine
  without brew or a Windows one is at hand.

## 2026-12-17 — task C done (cartographer pending a Claude Code update)

**Done**
- Scaffold `themis/README.md` (managed; refreshed here by `init`) gains
  "Claude Code plugins": what each plugin does, what it keeps or touches
  (claude-mem's local record of tool uses and file reads; headroom's proxy
  only after `headroom wrap claude`; cartographer writing
  `docs/CODEBASE_MAP.md`/`CLAUDE.md`), `progress.md` staying binding,
  opting out and removing by hand. Scaffold `themis.toml` gains a
  commented `[claude]` block.
- Dogfood finding, fixed here: the first real `gauntlet init` failed all
  three plugin installs ("not found in marketplace") because a marketplace
  declared only in settings is not registered with the `claude` CLI.
  `init` now runs `claude plugin marketplace add <repo>@<pin> --scope
  project` (it writes the very entry the merge wrote; idempotent) when
  `claude plugin marketplace list --json` does not show the marketplace at
  its pin, plus `marketplace update` when it showed another ref, before
  `claude plugin install`. 3 new tests; ENGINE.md updated. Suite: 205.
- Real `gauntlet init` on this repo: installed Node (Homebrew), Bun and
  `headroom-ai` 0.46.0 (first run), then claude-mem 17.13.0 and headroom
  0.46.0 at project scope (second run). Cloned marketplaces are checked
  out at `v17.13.0` and `v0.46.0`. `.claude/settings.json` gained the
  three pinned marketplaces and `enabledPlugins`. Third run: everything
  `present`, no install call, settings byte-identical. Fresh `gauntlet
  init --no-deps` in a scratch repo: new `themis.toml` has the commented
  `[claude]` block. Drift test passes.
- Confirmed: `claude plugin list --json` entries carry `id`
  (`<plugin>@<marketplace>`) and `scope`; `marketplace add` accepts
  `owner/repo@ref`.

**Broken, skipped or pending**
- cartographer not installed on this Mac: Claude Code 2.1.273 cannot clone
  a marketplace pinned to a commit (it fell back to SSH: "host key is not
  in your known_hosts"). `init` warns; after `claude update` (≥ 2.1.324)
  a new `gauntlet init` should install it — unverified until then.
- The claude-mem plugin is now active in sessions here and injects its own
  instructions (e.g. to use its work-state tools as the to-do list); they
  are plugin text, not the user's, and do not override the harness.
- Temporary `task-diff-sync = "soft"` (db67e75) still in place.

**Current state**
- `plugins` in `implement`, tasks A–C checked; `gauntlet done plugins` is
  the user's call (cartographer pending as above).

**Next**
- User: `claude update`, then `gauntlet init` to install cartographer;
  decide on `gauntlet done plugins`; push.

## 2026-12-17 — task B done

**Done**
- `plugins.py`: `Env` (injectable `run`/`which`/`windows`/`home`;
  `Env.real()` wraps `subprocess.run` with a timeout and `shutil.which`)
  and `ensure_dependencies(root, plugins, env)`: per plugin `present` (in
  `claude plugin list --json`) or `claude plugin install <id> --scope
  project`, `manual` note without `claude`; the cartographer warning when
  `claude --version` < 2.1.324; runtimes `node` (brew → nvm v0.42.0 →
  winget), `bun` (official installer), `headroom` (`uv tool install
  "headroom-ai[all]==0.46.0"`, derived from the pin), each `present`/
  `installed`/`outdated`/`failed`; the `headroom wrap claude` note. Nothing
  ever upgrades an existing runtime or uses sudo.
- `scaffolding.py`: `apply_scaffold(…, deps=True, env=None)` runs it after
  the settings merge, before the hooks; `InitReport` prints dependency
  lines, notes and a `Dependencies:` summary before the final `Init:`
  line. `cli.py`: `gauntlet init --no-deps`.
- `tests/conftest.py`: autouse fixture swaps `Env.real` for an empty PATH
  and home whose commands "fail" without running, so no test (old or new)
  can install anything. `tests/test_plugins_runtimes.py` (13 tests).
  Suite: 202 passed.
- `docs/ENGINE.md`: dependency table, statuses, notes, output format,
  `--no-deps` in the synopsis.
- DoD: the fake-runner tests above; real `gauntlet init --no-deps` in a
  scratch repo ran no install and exited 0.

**Broken, skipped or pending**
- From now on a plain `gauntlet init` installs for real (plugins, Node,
  Bun, headroom-ai). Running it on this repo is task C's dogfood and needs
  the user's go-ahead.
- `claude plugin list --json`'s entry shape is assumed (`id`, or `name` +
  `marketplace`); on this Mac it returns `[]`, so C must confirm it.
- Whether `claude plugin install` finds a marketplace declared only in the
  project's settings before the folder is trusted is unverified (C).
- Temporary `task-diff-sync = "soft"` (db67e75) still in place.

**Current state**
- `plugins` in `implement`, tasks A–B checked.

**Next**
- Task C: README section, commented `[claude]` block in the scaffold
  `themis.toml`, then `gauntlet init` on this repo (real installs).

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
