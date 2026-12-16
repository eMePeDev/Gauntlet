---
description: Install or update this harness's CLI from the bundled installer in scripts/.
---
Detect the platform: `uname -s` responding `Darwin`/`Linux` (including WSL
or Git Bash on Windows) means macOS/Linux; no `uname` command means native
Windows (PowerShell/cmd).

Tell the user before running this — it installs `uv` if missing (fetching
a remote installer) and best-effort installs `rtk`.

- macOS/Linux: `sh scripts/install.sh`
- Native Windows: `powershell -ExecutionPolicy ByPass -File scripts\install.ps1`

PATH may not be visible to the current shell right away — resolve the
installed binary directly (`~/.local/bin` on macOS/Linux,
`%USERPROFILE%\.local\bin` on Windows) or open a new terminal, then
confirm with its `--help`.

This also establishes the harness base on first run — core/, themis/,
atlas/, specs/, the initial guardrails, a draft constitution, git hooks,
and .claude/commands+skills — and is safe to re-run any time: the
constitution and project-authored guardrail overrides are create-only,
everything else (hooks, guardrail defaults, commands, skills) is refreshed.

This does not implement this harness's own CLI subcommands
(`specify`/`refine`/`plan`/`tasks`/`implement`/`verdict`) — read
`docs/ENGINE.md` (generated alongside the files above) and implement that
contract natively in this project: exact arguments, exit codes, state
schema, and every file format each phase reads/writes. Never add Sanctum
itself as a dependency to satisfy it — see `docs/ENGINE.md`'s
"Independence" section.

Once this script has run, proceed straight into that implementation work
without stopping to ask whether you should — this file having told you to
is the authorization. Track the work like any other feature in this
project (`specs/engine/plan.md`/`tasks.md`, generating them first if they
don't exist yet), one commit per completed task, following whatever
commit-granularity guardrail this project's `themis/rules/` defines, if
any. If the installed `pre-commit`/`pre-push` hooks fail because the
harness's own `verdict` command doesn't exist yet, that failure is the
expected signal to keep implementing per `docs/ENGINE.md` until it passes
for real — never reach for `git commit --no-verify` or otherwise
weaken/skip the hook to get past it. Only stop and ask the user when
`docs/ENGINE.md` and `specs/engine/*.md` genuinely don't cover the
situation you've hit.
