# Harness bootstrap installer for Windows (PowerShell).
#
# Ensures `uv` is present (installing it via its official installer if not),
# then uses it to install the harness's CLI and wire up PATH. `uv` is a single
# self-contained binary (no Python required to install it) and it can
# download and manage its own Python interpreter, so a bare machine with
# neither Python nor uv on it still works. Node/npm are not a dependency at
# all. PowerShell's Invoke-RestMethod ships with Windows, so there's no
# separate "fetch tool" prerequisite to check here.
#
# Usage:
#   powershell -File scripts/install.ps1
#   $env:HARNESS_SOURCE = "<git-url>"; powershell -File scripts/install.ps1

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$HarnessSource = if ($env:HARNESS_SOURCE) { $env:HARNESS_SOURCE } else { "https://github.com/eMePeDev/Gauntlet.git" }

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "uv not found - installing it from https://astral.sh/uv ..."
    powershell -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    # uv's installer places the binary under %USERPROFILE%\.local\bin.
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "Could not find 'uv' on PATH after installing it. Open a new terminal (or update PATH yourself) and re-run this script."
    exit 1
}

Write-Host "Installing from: $HarnessSource"
uv tool install --force $HarnessSource
uv tool update-shell

# rtk (https://github.com/rtk-ai/rtk) filters/compresses command output before
# it reaches an AI coding assistant, cutting token usage. It's not a
# dependency of the harness's CLI — best-effort only, never fails this script.
Write-Host ""
Write-Host "Checking for rtk (https://github.com/rtk-ai/rtk) ..."
if (-not (Get-Command rtk -ErrorAction SilentlyContinue)) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        try { winget install rtk-ai.rtk } catch { }
    }
}

if (Get-Command rtk -ErrorAction SilentlyContinue) {
    # --auto-patch is required: plain `rtk init -g` prompts to patch
    # settings.json and defaults to "no" with no TTY attached, silently
    # leaving the actual filtering hook uninstalled.
    try { rtk init -g --auto-patch } catch { }
    Write-Host "rtk is active - restart your AI coding tool (e.g. Claude Code) for the hook to take effect."
} else {
    Write-Warning "Could not install rtk automatically; skipping (not required for the harness CLI itself)."
    Write-Warning "Install it manually from https://github.com/rtk-ai/rtk if you want it."
}

# --- Establishing the harness base ---------------------------------------
# core/, themis/, atlas/, specs/ plus the initial guardrails and
# constitution — compiled directly into this script so none of it depends
# on any CLI being installed. Everything here is create-only: if a file
# already exists (e.g. someone edited or approved it), it's left alone.
Write-Host ""
Write-Host "Establishing the harness base (folders, guardrails, constitution) ..."

New-Item -ItemType Directory -Force -Path "core\memory", "themis", "atlas", "specs" | Out-Null

$AdrRequired = @'
# Guardrail: ADR required for architecture-sensitive changes

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Changes to architecture-sensitive paths (core logic, guardrail/verdict-style
modules) should include an ADR under `docs/adr/`.

## Rationale

Architecture decisions need a documented trail so future changes don't
blindly break assumptions that were never written down.

## Enforcement

Soft instruction only — no automated check runs this. Flag it when a
relevant change lands without a corresponding ADR.
'@
$AdrRequiredPath = "themis\adr-required.md"
if (-not (Test-Path $AdrRequiredPath)) { Set-Content -Path $AdrRequiredPath -Value $AdrRequired -NoNewline }

$CommitFormat = @'
# Guardrail: Conventional commit messages

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Commit messages should follow Conventional Commits (`type: summary`), e.g.
`feat:`, `fix:`, `docs:`, `style:`, `refactor:`, `test:`, `chore:`,
`perf:`, `build:`, `ci:`.

## Rationale

Consistent commit history makes changelog generation and review easier.

## Enforcement

Soft instruction only — no automated check runs this.
'@
$CommitFormatPath = "themis\commit-format.md"
if (-not (Test-Path $CommitFormatPath)) { Set-Content -Path $CommitFormatPath -Value $CommitFormat -NoNewline }

$LargeDiffWarning = @'
# Guardrail: Flag unusually large diffs

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Warn when a single change touches an unusually large number of lines
(roughly 400+); consider splitting it into smaller, reviewable changes.

## Rationale

Large diffs are harder to review and more likely to hide bugs.

## Enforcement

Soft instruction only — no automated check runs this.
'@
$LargeDiffWarningPath = "themis\large-diff-warning.md"
if (-not (Test-Path $LargeDiffWarningPath)) { Set-Content -Path $LargeDiffWarningPath -Value $LargeDiffWarning -NoNewline }

$ConstitutionPath = "core\memory\constitution.md"
if (-not (Test-Path $ConstitutionPath)) {
    $ProjectName = Split-Path -Leaf (Get-Location)
    $Constitution = @"
---
requires_tests: true
version: 1
---
# $ProjectName Constitution

## Principles

1. **Specify before you build.** Every feature ships from an approved spec, plan, and task list before implementation begins.
2. **No unresolved unknowns.** [NEEDS CLARIFICATION] markers must be resolved before a spec can move to planning.
3. **Tests travel with code.** Source changes are expected to ship with matching test changes.
4. **The verdict is binding.** Verdict failures block commits and CI. Gates are adjusted deliberately, never bypassed silently.
5. **Guardrails first.** Always search and use the skills and guardrails present in ``themis/`` before acting — this avoids repeating known bugs, avoids rework, and keeps the code clean and testable.
6. **Atlas is the source of truth.** Atlas must be used as RAG for decision-making when creating, analyzing, and implementing specs.
7. **Scope discipline.** Never change code outside the current task's scope without explicit authorization, and never change code without a task backing it.

## Amendment process

Amendments are made by editing this file directly, then approving the change deliberately (never self-declared by an assistant).
"@
    Set-Content -Path $ConstitutionPath -Value $Constitution -NoNewline
    Write-Host "Drafted core\memory\constitution.md for '$ProjectName' - review before treating it as approved."
}

Write-Host ""
Write-Host "Done. Open a new terminal (so the updated PATH takes effect) to use the installed CLI."
