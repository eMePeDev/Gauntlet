---
description: Install or update this harness's CLI and set this project up with `gauntlet init`.
---
Detect the platform: `uname -s` responding `Darwin`/`Linux` (including WSL
or Git Bash on Windows) means macOS/Linux; no `uname` command means native
Windows (PowerShell/cmd).

Tell the user before running this — it installs `uv` if missing (fetching
a remote installer) and best-effort installs `rtk`.

- macOS/Linux: `sh scripts/install.sh`
- Native Windows: `powershell -ExecutionPolicy ByPass -File scripts\install.ps1`

The installer installs the `gauntlet` CLI (editable when run from a
Gauntlet checkout), checks that it runs, then runs `gauntlet init` here
and exits with its status. `init` sets up `core/`, `themis/`,
`themis.toml`, `specs/`, the git hooks and `.claude/` commands and skills;
it is safe to re-run any time: the constitution, `themis.toml` and
guardrail prose are create-only, everything else it ships is refreshed.
Read its report: a `warning:` line needs no action unless it names
something you want; an `error:` line (exit 1) means an existing git hook
was not written by Gauntlet — tell the user, and only run
`gauntlet init --force` once they agree to replace it.

PATH may not be visible to the current shell right away — call the
binary by path (`$(uv tool dir --bin)/gauntlet`) or open a new terminal.
If `gauntlet` fails with `ModuleNotFoundError` on macOS, see the
troubleshooting note in `AGENTS.md`.

Never reach for `git commit --no-verify` or otherwise weaken or skip the
installed hooks.
