---
name: harness-bootstrap
description: Get this harness working on a fresh machine — install its CLI (via scripts/install.sh or install.ps1, already bundled in this repo) and (re)run its settlement, with zero outside context needed. Use whenever the harness's CLI isn't found, right after cloning this repo, or when the user says "configura esse projeto", "instala as dependências", "esse repo não está rodando", "bootstrap this repo", or similar.
user-invocable: true
---

# harness-bootstrap — get this repo working from a cold clone

Goal: whoever (human or AI) just cloned this repo, with no prior context
about it, ends up with its CLI installed and `core/`, `themis/`, `atlas/`,
`specs/` in place. Everything needed for this lives in this repo already —
`scripts/install.sh`/`install.ps1` are self-contained (their default
source is baked in; they don't need the original Sanctum checkout that
built them).

## Step 1 — is the CLI already available?

Try the binary name this repo's `README.md` or `.claude/commands/*.md`
reference (look at any `.claude/commands/themis-*.md` file — its body
shows the actual command, e.g. `sanctum specify ...`). Run
`command -v <that-binary>` (macOS/Linux/WSL/Git Bash) or
`Get-Command <that-binary> -ErrorAction SilentlyContinue` (PowerShell). If
it resolves, skip to Step 3.

## Step 2 — run this repo's own installer

Don't hand-roll install commands — this repo already carries what it
needs, generated for it specifically:

- **macOS/Linux** (`uname -s` responds `Darwin`/`Linux`, including WSL/Git
  Bash on Windows): `sh scripts/install.sh`
- **Native Windows** (PowerShell/cmd; no `uname`):
  `powershell -ExecutionPolicy ByPass -File scripts\install.ps1`

Tell the user before running it — it installs `uv` if missing (fetching a
remote installer) and best-effort installs `rtk`. If it fails because the
CLI's source isn't reachable yet (e.g. a private repo the user isn't
authenticated against, or the source project hasn't published an
installable package yet), report that plainly rather than retrying
blindly — this is an environment/access problem, not something to route
around.

PATH may not be visible to the *current* shell right away — resolve the
installed binary directly (`~/.local/bin` on macOS/Linux,
`%USERPROFILE%\.local\bin` on Windows) or open a new terminal.

## Step 3 — settlement

Run `<cli> settlement --path .` (same binary as Step 1/2). This is
idempotent — safe to run even if the repo already looks fully set up; it
only (re)creates what's missing and refreshes generated artifacts
(commands, skills, guardrail defaults, git hooks).

## Step 4 — report

Say plainly what was already there vs. what this just set up, and that
the CLI is ready to use.

## Notes

- Never assume a specific CLI binary name — read it from what's already
  in this repo (`.claude/commands/`), since it's aliased per-harness.
- If `.git` doesn't exist, ask before running `git init` — settlement's
  git-hook step needs it, but creating a repo isn't this skill's call to
  make silently.
