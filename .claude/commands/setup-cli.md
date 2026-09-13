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
atlas/, specs/, the initial guardrails, and a draft constitution — all
create-only, so re-running it never overwrites anything already edited.
