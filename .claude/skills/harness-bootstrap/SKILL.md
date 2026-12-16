---
name: harness-bootstrap
description: Get this harness working on a fresh machine — install the gauntlet CLI and set the project up with `gauntlet init` (guardrails, hooks, Claude Code commands), with zero outside context needed. Use whenever the gauntlet CLI isn't found, right after cloning this repo, or when the user says "configura esse projeto", "instala as dependências", "esse repo não está rodando", "bootstrap this repo", or similar.
user-invocable: true
---

# harness-bootstrap — get this repo working from a cold clone

Goal: whoever (human or AI) just cloned this repo, with no prior context
about it, ends up with the `gauntlet` CLI installed and the project set up
by `gauntlet init`: `core/`, `themis/`, `themis.toml`, `specs/`, git hooks
enforcing the verdict, and `.claude/` commands and skills.

## Step 1 — is it already set up?

Run `command -v gauntlet` (macOS/Linux/WSL/Git Bash) or
`Get-Command gauntlet -ErrorAction SilentlyContinue` (PowerShell), then
`gauntlet version`. If it runs AND `.git/hooks/pre-commit` contains
`# Managed by gauntlet init`, the repo is already set up — skip to Step 3.

## Step 2 — install and run `gauntlet init`

Tell the user before installing anything — the installer fetches `uv` if
missing and best-effort installs `rtk`.

- **This repo is Gauntlet itself** (it has `scripts/install.sh`): run its
  installer, which installs the CLI editable from this checkout and ends
  by running `gauntlet init`:
  - macOS/Linux (`uname -s` responds `Darwin`/`Linux`): `sh scripts/install.sh`
  - Native Windows (no `uname`):
    `powershell -ExecutionPolicy ByPass -File scripts\install.ps1`
- **Any other project:** if `gauntlet` is missing, install it with
  `uv tool install gauntlet-sdd --from git+https://github.com/eMePeDev/Gauntlet.git`
  (install `uv` first from https://docs.astral.sh/uv if needed), then run
  `gauntlet init` at the repository root.

If the CLI's source isn't reachable (no network, or a private repo the
user isn't authenticated against), report that plainly rather than
retrying blindly.

Read `init`'s report. `warning:` lines need no action unless they name
something the user wants. An `error:` line (exit 1) means an existing git
hook was not written by Gauntlet: tell the user, and run
`gauntlet init --force` only once they agree to replace it.

PATH may not be visible to the *current* shell right away — call the
binary by path (`$(uv tool dir --bin)/gauntlet`) or open a new terminal.
On macOS, `ModuleNotFoundError: No module named 'gauntlet'` from an
editable install means the `.pth` file got the `hidden` flag: run
`chflags nohidden "$(uv tool dir)"/gauntlet-sdd/lib/python*/site-packages/*.pth`.

## Step 3 — report

Say plainly what was already there vs. what this just set up, and that
the CLI is ready to use.

## Notes

- If `.git` doesn't exist, ask before running `git init` — `init` skips
  the git hooks without it, but creating a repo isn't this skill's call to
  make silently.
- Never weaken or skip the installed hooks (`--no-verify`).
