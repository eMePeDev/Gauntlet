# Implementation Plan: plugins

**Depends on:** `specs/plugins/spec.md` (refined and approved)

## Approach

One new module, `src/gauntlet/plugins.py`, owns everything this feature
adds: the pinned catalogue, the settings merge and the runtime installs.
`scaffolding.apply_scaffold` calls into it; `config.py` and `cli.py` get
small extensions. Every engine-level change ships with the
`docs/ENGINE.md` paragraph that describes it, in the same commit.

1. **Catalogue** (`plugins.py`, FR1, FR7). A frozen `Plugin` dataclass
   per plugin — `id` (`cartographer`/`claude-mem`/`headroom`),
   `marketplace` (`cartographer-marketplace`/`thedotmack`/
   `headroom-marketplace`), `repo`, `pin` (tag or full commit SHA) and
   `runtimes` (tuple of runtime ids) — in one ordered tuple `PLUGINS`.
   This is the only place pins live; a bump is a one-line change here
   plus ENGINE.md's table, reviewed like any other change.
   - cartographer: `kingbootoshi/cartographer` @
     `a62d16981b6aa1f5f6ef56701c49b81a16a8e30a`, no runtimes;
   - claude-mem: `thedotmack/claude-mem` @ `v17.13.0`, runtimes `node`,
     `bun`;
   - headroom: `headroomlabs-ai/headroom` @ `v0.46.0`, runtime
     `headroom` (installed as `headroom-ai[all]==0.46.0`).
   - `enabled_id(plugin)` = `"<id>@<marketplace>"`;
     `marketplace_source(plugin)` = `{"source": "github", "repo": …,
     "ref": pin}` (see "Pin key" below).

2. **Selection** (`config.py`, FR3). `GauntletConfig.claude_plugins:
   list[str] | None = None`, loaded from `[claude] plugins`; `None`
   (absent) means all three. `save` writes `[claude]` back only when set,
   so existing `themis.toml` files round-trip without churn (the same
   rule as `[github]`). `plugins.selected(config) -> (list[Plugin],
   warnings)` keeps catalogue order and turns each unknown id into a
   warning naming it and the valid ids. The scaffold's user-owned
   `themis.toml` gains a commented `# [claude]` block documenting the key
   (new projects only; existing files are user-owned and untouched).

3. **Settings merge** (`plugins.merge_plugin_settings(root, selected,
   report)`, FR2, FR7). Replaces the body of
   `scaffolding.merge_rtk_session_hook` with one shared merge so
   `.claude/settings.json` is read once, written at most once and
   reported once:
   - read via the existing logic (absent → `{}`; non-object, or a
     `hooks`, `extraKnownMarketplaces` or `enabledPlugins` that is not an
     object → file left byte-identical, one warning, nothing from either
     the rtk hook or the plugins applied);
   - rtk hook: unchanged rule (append when absent);
   - for each selected plugin: `extraKnownMarketplaces[<marketplace>]`
     absent → add `{"source": marketplace_source(p)}`; present with
     `source.source == "github"` and `source.repo == p.repo` but a
     different pin (or none) → replace the pin (the one value `init` may
     change, FR7); present pointing anywhere else → leave it, warn;
     `enabledPlugins[enabled_id(p)]` absent → `true`; present (incl.
     `false`) → leave it;
   - write via temp file + rename only when something changed; one
     report line `created`/`refreshed`/`unchanged` for the file.
   `scaffolding.merge_rtk_session_hook` is removed; its tests move to the
   new function unchanged in behaviour.

4. **Runtime installs** (`plugins.ensure_runtimes(selected, runner,
   report)`, FR4). Runtimes are the union of the selected plugins',
   checked in a fixed order: `node`, `bun`, `headroom`. Every external
   command goes through an injectable `Runner` (default: `subprocess.run`
   with a timeout, `check=False`, output captured), so tests fake all of
   it and nothing ever touches the network.
   - **Detect:** `shutil.which` (plus `~/.bun/bin/bun` and the uv tool
     bin dir for `headroom`, where fresh installs land before PATH is
     updated); version from `node --version` / `bun --version`
     (`headroom` has no minimum beyond being present).
   - **node** ≥ 20.12: absent → `brew install node` when `brew` is on
     PATH; else on macOS/Linux nvm's install script pinned to a release
     tag, then `nvm install --lts` in a `bash -lc`; on Windows `winget
     install -e --id OpenJS.NodeJS.LTS`. Present but older →
     report line `outdated` plus a warning; never upgraded.
   - **bun** ≥ 1.2.16: absent → `curl -fsSL https://bun.sh/install |
     bash` (POSIX) / `powershell -c "irm bun.sh/install.ps1 | iex"`
     (Windows); older → `outdated` + warning.
   - **headroom:** absent → `uv tool install --python 3.13
     "headroom-ai[all]==0.46.0"`; `uv` resolved with `shutil.which`.
     After `present`/`installed`, one note: run `headroom wrap claude`
     yourself to turn the proxy on (never run by `init`).
   - Each runtime gets one report line in a new runtime section:
     `present`, `installed`, `outdated` or `failed`; `failed` adds a
     warning with the manual command. None of this changes `report.ok`,
     so the exit code is unchanged.
   - `InitReport` gains `runtimes: list[tuple[str, str]]`; `format`
     prints them after the file lines and appends `Runtimes: N present,
     N installed, N outdated, N failed` when there is any.

5. **Wiring** (`scaffolding.py`, `cli.py`). `apply_scaffold(root,
   project_name, force=False, deps=True, runner=None)`: after the file
   pass, load the config, compute the selection, run the settings merge,
   then `ensure_runtimes` unless `deps` is false, then the git hooks
   (still last). `gauntlet init` gains `--no-deps`.

6. **Contract and docs** (FR5, FR6). ENGINE.md's `gauntlet init` section:
   settings merge rules (marketplaces, pins, `enabledPlugins`, foreign
   sources), the pin table, runtime install order/commands/statuses,
   `--no-deps`, the proxy note, output format and the unchanged exit
   code; the `themis.toml` schema gains `[claude] plugins`. The managed
   `themis/README.md` (edited in the scaffold, refreshed here by `init`)
   gets a "Claude Code plugins" section: what each plugin does, what data
   it keeps (claude-mem's local database of tool uses and file reads,
   summarised by the model; headroom's local proxy in the path of model
   requests once wrapped; cartographer writing `docs/CODEBASE_MAP.md` and
   `CLAUDE.md`), how to opt out (`[claude] plugins`, then remove the
   entries by hand — `init` never deletes) and that `progress.md` stays
   the binding handoff record.

7. **Dogfood.** `gauntlet init` here (with the real runner) declares the
   three plugins in this repo's `.claude/settings.json` and installs the
   runtimes this Mac lacks (Node is missing today); the drift test still
   passes.

### Pin key (confirmed)

Claude Code's marketplace-reference docs: a `github` marketplace source
takes `repo`, `ref`, `path`, `sparsePaths`; `ref` is "branch, tag, or the
full lowercase SHA of a commit", defaulting to the default branch. There
is no `sha` key at marketplace level, and `enabledPlugins` maps
`<plugin>@<marketplace>` to a boolean only, so the marketplace `ref` is
the whole pin. All three marketplaces list their plugins by relative path
(`./plugins/…`, `./plugin`), so the marketplace `ref` pins the plugin
code too.

- **A SHA `ref` needs Claude Code v2.1.324 or later**; older versions
  cannot load a marketplace pinned that way. Tags (claude-mem, headroom)
  have no such floor. cartographer publishes no tags, so its pin is a SHA.
  `init` reads `claude --version` and, when it is older than 2.1.324,
  warns that cartographer will not load until Claude Code is updated.
- **Declaring is not installing.** The docs say the project's
  `extraKnownMarketplaces` registers the marketplace only once the
  folder's trust dialog is accepted, and that `enabledPlugins` "doesn't
  install the plugin": each person runs `claude plugin install
  <plugin>@<marketplace> --scope project`. With dependencies on, `init`
  therefore also runs that command for each selected plugin when the
  `claude` CLI is on PATH (reported `installed`/`present`/`failed` like
  the runtimes), and prints it as a manual step otherwise.

## Affected areas

- `src/gauntlet/plugins.py` (new): catalogue, selection, settings merge,
  runtime detection and installs.
- `src/gauntlet/scaffolding.py`: `apply_scaffold` wiring, `InitReport`
  runtime lines; `merge_rtk_session_hook` folded into the new merge.
- `src/gauntlet/config.py`: `[claude] plugins`.
- `src/gauntlet/cli.py`: `init --no-deps`.
- `src/gauntlet/scaffold/user/themis.toml`: commented `[claude]` block.
- `src/gauntlet/scaffold/managed/themis/README.md` → refreshed
  `themis/README.md`.
- `docs/ENGINE.md`: `gauntlet init` section and `themis.toml` schema.
- `.claude/settings.json` (this repo, via `init`).
- Tests: new `tests/test_plugins_settings.py`,
  `tests/test_plugins_runtimes.py`; `tests/test_init_claude.py` moves to
  the new merge; `tests/test_config.py` gains `[claude]` round-trip.

## Slices (one commit each)

- **A — catalogue, selection, settings merge** (steps 1–3, CLI unchanged)
  with their ENGINE.md paragraphs and tests.
- **B — runtime installs** (step 4) behind the fake runner, plus
  `--no-deps` and the report format (step 5).
- **C — docs and dogfood** (steps 6–7): README section, scaffold
  `themis.toml`, `init` on this repo.

## Risks

- **Pinned code still runs on every adopter's machine.** claude-mem hooks
  almost every event; headroom starts a local service. Mitigation: pins
  (FR7), plain data-handling docs, `[claude] plugins` to opt out, the
  proxy left to each person.
- **The pin could be ignored**, silently tracking the default branch.
  Mitigation: `ref` confirmed from the docs; the dogfood checks the
  checked-out commit of each cloned marketplace under
  `~/.claude/plugins/`.
- **cartographer's SHA pin fails on Claude Code < 2.1.324** (this Mac has
  2.1.273). Mitigation: `init` warns with the version found; the
  dogfood needs Claude Code updated first.
- **Installs that pipe a remote script to a shell** (nvm, Bun) run
  third-party code. Mitigation: only when the runtime is absent, nvm's
  script pinned to a tag, Homebrew preferred where it exists, every
  command echoed in the report, `--no-deps` to skip all of it.
- **`init` gets slow or hangs** on a network install. Mitigation: a
  timeout per command; a timeout is `failed` with the manual command,
  never an error.
- **`nvm` installs into a shell profile** the current process does not
  see, so `node` may still be missing right after. Mitigation: detection
  re-checks nvm's own path; when still absent the line says to open a new
  shell.
- **Folding the rtk merge into the new merge** could change its
  behaviour. Mitigation: the existing rtk tests move over unchanged and
  must pass as they are.
- **Pin bump drift** between `PLUGINS`, ENGINE.md's table and the
  `headroom-ai` version. Mitigation: a test asserts the headroom install
  version equals its plugin pin, and that ENGINE.md lists every pin in
  `PLUGINS`.
