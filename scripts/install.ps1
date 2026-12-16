# Gauntlet installer for Windows (PowerShell).
#
# Installs uv if missing (it brings its own Python, so nothing else needs to
# be on the machine), best-effort installs rtk, installs the `gauntlet` CLI,
# then runs `gauntlet init` in the current directory and exits with its
# status. Everything `init` writes ships inside the CLI package itself
# (src/gauntlet/scaffold/), so this script carries no file contents.
#
# Usage (from the project to set up):
#   powershell -ExecutionPolicy ByPass -File C:\path\to\Gauntlet\scripts\install.ps1
#   $env:HARNESS_SOURCE = "<git-url-or-path>"; ...install.ps1   # CLI from elsewhere
$ErrorActionPreference = "Stop"

$HarnessSource = if ($env:HARNESS_SOURCE) { $env:HARNESS_SOURCE } else { "https://github.com/eMePeDev/Gauntlet.git" }
$Checkout = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

function Assert-LastExit([string]$Description) {
    if ($LASTEXITCODE -ne 0) {
        Write-Error "$Description failed (exit $LASTEXITCODE)."
        exit 1
    }
}

# --- uv ---------------------------------------------------------------------
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "uv not found - installing it from https://astral.sh/uv ..."
    powershell -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "Could not find 'uv' after installing it. Open a new terminal and re-run."
    exit 1
}

# --- rtk (optional token filter; never fails this script) --------------------
if (-not (Get-Command rtk -ErrorAction SilentlyContinue)) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        try { winget install rtk-ai.rtk } catch { }
    }
}
if (Get-Command rtk -ErrorAction SilentlyContinue) {
    # --auto-patch: without a TTY, plain `rtk init -g` silently declines.
    try { rtk init -g --auto-patch | Out-Null } catch { }
} else {
    Write-Warning "rtk not installed (optional): https://github.com/rtk-ai/rtk"
}

# --- gauntlet CLI ------------------------------------------------------------
# Inside a Gauntlet checkout, install it editable so the CLI (and the git
# hooks that call it) always run this checkout's source.
$Pyproject = Join-Path $Checkout "pyproject.toml"
if ((Test-Path $Pyproject) -and (Select-String -Path $Pyproject -Pattern '^name = "gauntlet-sdd"' -Quiet)) {
    Write-Host "Installing the gauntlet CLI from this checkout (editable): $Checkout"
    uv tool install --editable --force $Checkout
} else {
    Write-Host "Installing the gauntlet CLI from: $HarnessSource"
    uv tool install --force $HarnessSource
}
Assert-LastExit "uv tool install"
try { uv tool update-shell | Out-Null } catch { }

# `uv tool update-shell` only affects new shells: call the binary by path.
$Gauntlet = Join-Path (uv tool dir --bin) "gauntlet.exe"
if (-not (Test-Path $Gauntlet)) {
    Write-Error "The install finished but $Gauntlet is missing."
    exit 1
}
& $Gauntlet version
Assert-LastExit "$Gauntlet version"

Write-Host ""
& $Gauntlet init
exit $LASTEXITCODE
