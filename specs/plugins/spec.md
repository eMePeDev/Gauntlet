# Feature Specification: plugins

**Status:** draft
**Created from:** `gauntlet specify`

## Summary

`gauntlet init` offers three third-party Claude Code plugins to every
project that adopts the harness: **cartographer** (maps a codebase into
`docs/CODEBASE_MAP.md`), **claude-mem** (persistent memory across
sessions) and **headroom** (compresses the context sent to the model).
`init` declares their marketplaces and enables them in the project's
`.claude/settings.json`, merged like the rtk hook, so the whole team shares one
pinned set, and — since declaring a plugin does not install it — also
installs each plugin for the project with the `claude` CLI. `init` also
installs, best-effort and only when missing, the runtimes the plugins
need — Node.js and Bun for claude-mem, the `headroom-ai` CLI for headroom
— so the installer (which ends in `gauntlet init`) and the bootstrap path
(`uv tool install` + `gauntlet init`) both leave a machine ready. The
project can turn any plugin off in `themis.toml`; a failed install is a
warning, never a failed `init`.

### Why

The harness already sets up guardrails, hooks and commands for every
adopter; these plugins cover what it does not: a navigable map of an
unfamiliar codebase, memory that survives between sessions, and fewer
tokens per turn. Declaring them in versioned project settings makes the
whole team get the same set, instead of each person installing by hand.

## User Scenarios

- **New adopter.** `gauntlet init` on a fresh project writes
  `extraKnownMarketplaces` and `enabledPlugins` for the three plugins into
  `.claude/settings.json` and runs `claude plugin install
  <plugin>@<marketplace> --scope project` for each. Opening the project
  in Claude Code and accepting the folder's trust dialog registers the
  marketplaces, and the plugins load.
- **Teammate cloning the project.** The plugins are declared in the
  versioned settings but not installed on their machine; running
  `gauntlet init` (or the installer, which ends in it) installs them.
- **No `claude` CLI.** When `claude` is not on PATH (`init` run in CI or
  before Claude Code is installed), `init` prints the install command per
  plugin as a manual step and still exits 0.
- **Existing adopter.** Re-running `gauntlet init` adds the entries that
  are missing and reports `.claude/settings.json` as `refreshed`; anything
  already there — other plugins, other hooks, permissions — is left alone.
- **Opting out.** A project sets `[claude] plugins = ["cartographer"]` in
  `themis.toml`; `init` then declares only cartographer. A plugin a
  person explicitly disabled (`false` in `enabledPlugins`) is never
  re-enabled by `init`.
- **Missing runtime.** On a teammate's machine without Node.js, Bun or
  the `headroom` CLI, `init` installs what is missing and prints each
  install. Where an install cannot be done (no network, no supported
  method), `init` prints one warning naming the manual command, still
  exits 0, and the session itself must not break.
- **Runtime already present.** Re-running `init` on a ready machine makes
  no install call and reports the runtimes as present.
- **Skipping installs.** `gauntlet init --no-deps` (CI, locked-down
  machines) declares the plugins but installs nothing.
- **This repo.** Gauntlet consumes its own scaffold: `gauntlet init` here
  declares the three plugins in this repo's `.claude/settings.json`.

## Functional Requirements

1. **Plugins shipped.** Exactly these, by marketplace (GitHub repository),
   plugin id and pinned version (FR7):
   - `cartographer@cartographer-marketplace` — `kingbootoshi/cartographer` at
     commit `a62d16981b6aa1f5f6ef56701c49b81a16a8e30a` (the repository has
     no tags; plugin version 1.4.0) (a skill; no hooks, no runtime beyond Claude Code);
   - `claude-mem@thedotmack` — `thedotmack/claude-mem` at tag
     `v17.13.0` (hooks on nearly
     every lifecycle event; needs Node.js ≥ 20.12 and Bun ≥ 1.2.16, which
     it tries to install);
   - `headroom@headroom-marketplace` — `headroomlabs-ai/headroom` at
     tag `v0.46.0` (session
     and Bash hooks that start a local Headroom proxy; needs the
     `headroom-ai` CLI, and is a no-op with one diagnostic without it).
2. **Settings merge.** `init` merges into `.claude/settings.json`:
   `extraKnownMarketplaces.<name> = {"source": {"source": "github",
   "repo": "<owner>/<name>", <pin>}}`, where `<pin>` is the pinned tag or
   commit in the form Claude Code's marketplace source accepts (the plan
   confirms the exact key) and `enabledPlugins["<plugin>@<market>"] =
   true`, for each plugin selected (FR3). Only missing keys are added;
   an existing value is never changed (an explicit `false` stays `false`).
   Written via temp file + rename only when something changed; an
   unparseable or unexpectedly shaped file is left byte-identical with a
   warning, exactly like the rtk hook merge. The report lists the file
   once (`created`/`refreshed`/`unchanged`).
3. **Selection.** `themis.toml` `[claude] plugins` lists the plugin ids
   (`cartographer`, `claude-mem`, `headroom`) `init` declares; absent =
   all three. An unknown id makes `init` warn and skip it. Removing an id
   later does not remove its entries from `settings.json` (init never
   deletes); the README says how to remove one by hand.
4. **Dependency install.** Unless `--no-deps` is given, after the
   settings merge and before the git hooks, `init` makes sure each
   selected plugin and its runtime are installed:
   - **The plugin itself:** when the `claude` CLI is on PATH and the
     plugin is not already installed for the project, `claude plugin
     install <plugin>@<marketplace> --scope project`; an installed plugin
     makes no call; without `claude`, the command is printed as a manual
     step. Declaring a plugin in settings does not install it (Claude
     Code's own documented behaviour), hence this step.
   - **headroom:** the `headroom` CLI — when absent, `uv tool install
     --python 3.13 "headroom-ai[all]==0.46.0"`, the CLI version matching
     the pinned plugin (the install headroom documents for
     coding agents; uv is always there, since it installed `gauntlet`).
   - **claude-mem:** Node.js ≥ 20.12 — when absent, `brew install node`
     if Homebrew is available, otherwise nvm's official install script
     then `nvm install --lts` on macOS/Linux, and `winget install
     OpenJS.NodeJS.LTS` on Windows; a Node older than 20.12 is never
     upgraded or replaced, only reported. Bun ≥ 1.2.16 — when absent,
     Bun's official installer (`curl -fsSL https://bun.sh/install | bash`,
     or `irm bun.sh/install.ps1 | iex` on Windows).
   - Nothing that needs `sudo` or an interactive password (no apt/dnf).
   - Each plugin and runtime is reported as `present`, `installed` or
     `failed` (a runtime that is too old: `outdated`);
     `failed` is a warning with the manual command and never changes the
     exit code. A runtime already present makes no install call.
   - `init` does not turn on Headroom's proxy (`headroom init`/`headroom
     wrap claude`): that reroutes all of a person's Claude traffic on the
     machine, so it stays their own step, and `init` prints it as the
     next step after installing the CLI.
5. **Contract and docs.** `docs/ENGINE.md`'s `gauntlet init` section and
   `themis.toml` schema document the plugins, the merge rules and
   `[claude] plugins`; `themis/README.md` (managed) or a new managed doc
   explains each plugin's data handling (FR6).
6. **Data handling is stated, not hidden.** The docs say plainly that
   claude-mem records tool uses and file reads into a local database and
   summarises them with the model, and that headroom routes model traffic
   through a local proxy — so an adopter can opt out knowingly.
7. **Pinned versions.** Every marketplace is declared, in its source's
   `ref`, at the tag or commit listed in FR1, never at a moving branch, so an upstream change
   cannot reach adopters' sessions until Gauntlet bumps the pin in its own
   scaffold (a reviewed change, like any other). The pins live in one
   place in `src/gauntlet/`; ENGINE.md lists them. When `init` finds a
   marketplace entry it declared at an older pin of the same repository,
   it updates the pin and reports the file `refreshed` (that is the only
   existing value `init` changes); an entry pointing anywhere else is the
   project's own and is left alone with a warning.
8. **Claude Code version.** A commit `ref` (cartographer's pin) needs
   Claude Code 2.1.324 or later. `init` reads `claude --version` and,
   when it is older, warns that cartographer will not load until Claude
   Code is updated; never an error.
9. **Tests** cover: fresh merge, re-run unchanged, existing entries kept,
   explicit `false` kept, every marketplace declared with its pin, an
   older Gauntlet pin bumped, a foreign source left alone with a warning,
   `[claude] plugins` subset, unknown id warning,
   broken settings left byte-identical; for runtimes, with every command
   faked (no test ever installs anything or touches the network): each
   runtime missing → its install command runs, present → no call, a
   failing install → one warning and exit 0, Node too old → reported, not
   replaced, `--no-deps` → no call, a deselected plugin's runtime not
   installed; each plugin not installed → its `claude plugin install`
   runs, installed → no call, no `claude` → printed as a manual step,
   an old `claude --version` → the cartographer warning; and the drift test still passes for this repo.

## Out of Scope

- Upgrading or replacing a runtime that is already installed, and any
  install through a system package manager that needs `sudo`.
- Turning on Headroom's proxy for the person (`headroom init` / `wrap`).
- Changing `scripts/install.sh`/`install.ps1`: they already end in
  `gauntlet init`, which now does the installs.
- Configuring the plugins themselves (claude-mem settings, headroom
  deployment, cartographer output paths).
- Removing plugin entries from `settings.json`.
- Any plugin beyond these three, or a generic plugin registry command.

## Decisions

- **Versions are pinned** (FR7): tag where the repository publishes one,
  commit otherwise; bumping a pin is a Gauntlet change.
- **All three stay on by default**, overlaps notwithstanding: claude-mem
  complements `progress.md` (which stays the binding handoff record per
  `GR-session-handoff`), cartographer complements Atlas, and headroom
  complements rtk. A project narrows the set with `[claude] plugins`.
- **Headroom's proxy stays each person's own step** (FR4): `init`
  installs the CLI and prints `headroom wrap claude` as the next step,
  never runs it.
