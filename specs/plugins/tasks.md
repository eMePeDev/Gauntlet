# Tasks: plugins

Generated from `specs/plugins/plan.md`. Check off tasks as you
implement them — `gauntlet verdict` checks these boxes against your diff.

Each task is an independently demonstrable vertical slice
(`GR-mvp-sized-tasks`), gets its own commit (`GR-commit-per-flow`), and
updates the `docs/ENGINE.md` paragraph for what it adds in that same
commit. No test installs anything or touches the network: every external
command goes through the injectable runner.

- [ ] **A — declare the pinned plugins in `.claude/settings.json`.** New
      `src/gauntlet/plugins.py` with the `Plugin` catalogue `PLUGINS`
      (id, marketplace, repo, pin, runtimes; cartographer @
      `a62d16981b6aa1f5f6ef56701c49b81a16a8e30a`, claude-mem @ `v17.13.0`,
      headroom @ `v0.46.0`), `enabled_id`, `marketplace_source` (`ref` =
      pin) and `selected(config)`; `GauntletConfig.claude_plugins` from
      `[claude] plugins` (saved only when set); `merge_plugin_settings`
      replacing `scaffolding.merge_rtk_session_hook` — one read, at most
      one write (temp file + rename), one report line — adding the rtk
      hook, each selected plugin's `extraKnownMarketplaces` entry and
      `enabledPlugins` entry when absent, bumping an older Gauntlet pin of
      the same repository, and leaving a foreign source (with a warning)
      and any existing `enabledPlugins` value, `false` included.
      `apply_scaffold` calls it in place of the rtk merge. ENGINE.md: the
      settings merge rules, the pin table and `[claude] plugins` in the
      `themis.toml` schema.
      **DoD:** tests: fresh project gets all three marketplaces with their
      `ref` and all three `enabledPlugins` true, plus the rtk hook; second
      run `unchanged` and byte-identical; other keys, hooks and plugins
      preserved; an explicit `false` stays `false`; an older pin of the
      same repo is bumped (`refreshed`); a marketplace of the same name
      pointing elsewhere is left with a warning; `[claude] plugins =
      ["cartographer"]` declares only cartographer; an unknown id warns and
      is skipped; a non-object file or a non-object `hooks`/
      `extraKnownMarketplaces`/`enabledPlugins` is left byte-identical with
      one warning and exit 0; `themis.toml` without `[claude]` round-trips
      without diff; every pin in `PLUGINS` appears in ENGINE.md. The
      existing rtk tests in `tests/test_init_claude.py` pass unchanged in
      behaviour.

- [ ] **B — install the plugins and their runtimes.** `Runner` protocol
      (default: `subprocess.run`, timeout, `check=False`, captured
      output) and `ensure_dependencies(selected, runner, report)` in
      `plugins.py`: for each selected plugin not installed for the
      project, `claude plugin install <plugin>@<marketplace> --scope
      project` when `claude` is on PATH, else printed as a manual step;
      `claude --version` older than 2.1.324 → warning that cartographer
      will not load; runtimes in order `node` (≥ 20.12: `brew install
      node`, else nvm's install script pinned to a tag + `nvm install
      --lts`, `winget` on Windows), `bun` (≥ 1.2.16: Bun's official
      installer), `headroom` (`uv tool install --python 3.13
      "headroom-ai[all]==0.46.0"`), each reported `present`/`installed`/
      `outdated`/`failed` (failed and outdated add a warning with the
      manual command), and the `headroom wrap claude` next-step note.
      `InitReport` gains the dependency lines and their summary;
      `apply_scaffold(…, deps=True, runner=None)` runs this after the
      settings merge and before the hooks; `gauntlet init --no-deps`.
      None of it changes the exit code. ENGINE.md: install order,
      commands, statuses, `--no-deps`, the proxy note, output format.
      **DoD:** tests with a fake runner and fake PATH: each runtime
      missing → its command runs; present → no call; an install that
      fails or times out → one warning and exit 0; Node 18 → `outdated`,
      never replaced; Homebrew absent → nvm path; Windows → winget/bun
      PowerShell commands; a plugin not installed → its `claude plugin
      install` runs, installed → no call, no `claude` → printed manual
      step; `claude --version` 2.1.273 → the cartographer warning;
      `--no-deps` → zero runner calls; `[claude] plugins =
      ["cartographer"]` → no runtime installed; headroom's install
      version equals its plugin pin; `headroom wrap` is never run.

- [ ] **C — docs and dogfood.** Managed `themis/README.md` (edited in
      `src/gauntlet/scaffold/managed/`, refreshed here by `init`) gains a
      "Claude Code plugins" section: what each plugin does, what data it
      keeps (claude-mem's local database of tool uses and file reads
      summarised by the model; headroom's proxy in the path of model
      requests once wrapped; cartographer writing `docs/CODEBASE_MAP.md`
      and `CLAUDE.md`), opting out with `[claude] plugins` and removing
      entries by hand, `progress.md` staying the binding handoff record,
      and the Claude Code 2.1.324 floor. Scaffold user `themis.toml`
      gains a commented `[claude]` block. Then `gauntlet init` on this
      repo with the real runner.
      **DoD:** drift test passes; `gauntlet init` here declares the three
      pinned plugins in `.claude/settings.json`, reports each plugin and
      runtime, and a second run makes no install call; each cloned
      marketplace under `~/.claude/plugins/` is checked out at its pin
      (needs Claude Code ≥ 2.1.324 on this Mac — update it first, or
      record cartographer as pending); a fresh `gauntlet init --no-deps`
      in a temp project shows the commented `[claude]` block in its new
      `themis.toml`.
