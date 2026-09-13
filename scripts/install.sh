#!/usr/bin/env sh
# Harness bootstrap installer for macOS and Linux.
#
# Ensures `uv` is present (installing it via its official installer if not),
# then uses it to install the harness's CLI and wire up PATH. `uv` is used
# deliberately: it's a single self-contained binary (no Python required to
# install it) and it can download and manage its own Python interpreter, so
# a bare machine with neither Python nor uv on it still works — there's
# nothing else to pre-install. Node/npm are not a dependency at all.
#
# The only real prerequisite is a way to fetch the uv installer script:
# curl or wget. Both are missing on some minimal Linux images, so this
# script tries both and gives an actionable error if neither is present
# (it deliberately does not run a package-manager install for you, since
# that usually needs sudo and shouldn't happen without your say-so).
#
# Also best-effort installs rtk (https://github.com/rtk-ai/rtk), a token
# filter for AI coding assistants, if it's missing — never required, never
# fails this script.
#
# Usage:
#   ./scripts/install.sh                    # installs from this checkout
#   HARNESS_SOURCE=<git-url> ./scripts/install.sh   # installs from elsewhere
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
HARNESS_SOURCE="${HARNESS_SOURCE:-https://github.com/eMePeDev/Gauntlet.git}"

fetch_uv_installer() {
  if command -v curl >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- https://astral.sh/uv/install.sh | sh
  else
    echo "Neither 'curl' nor 'wget' is available, so this script can't" >&2
    echo "download the uv installer. Install one of them first, e.g.:" >&2
    echo "  Debian/Ubuntu: sudo apt-get install -y curl" >&2
    echo "  Fedora/RHEL:   sudo dnf install -y curl" >&2
    echo "  Alpine:        sudo apk add curl" >&2
    echo "  Arch:          sudo pacman -S curl" >&2
    echo "then re-run this script." >&2
    exit 1
  fi
}

if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found — installing it from https://astral.sh/uv ..."
  fetch_uv_installer
  # uv's installer places the binary under ~/.local/bin (older releases used
  # ~/.cargo/bin); add both so the rest of this script can find it.
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi

if ! command -v uv >/dev/null 2>&1; then
  echo "Could not find 'uv' on PATH after installing it." >&2
  echo "Open a new terminal (or update PATH yourself) and re-run this script." >&2
  exit 1
fi

echo "Installing from: $HARNESS_SOURCE"
uv tool install --force "$HARNESS_SOURCE"
uv tool update-shell

# rtk (https://github.com/rtk-ai/rtk) filters/compresses bash command output
# before it reaches an AI coding assistant, cutting token usage. It's not a
# dependency of the harness's CLI — best-effort only, never fails this script.
echo
echo "Checking for rtk (https://github.com/rtk-ai/rtk) ..."
if ! command -v rtk >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then
    brew install rtk || true
  elif command -v curl >/dev/null 2>&1; then
    curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh | sh || true
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh | sh || true
  fi
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi

if command -v rtk >/dev/null 2>&1; then
  # --auto-patch is required: plain `rtk init -g` prompts to patch
  # ~/.claude/settings.json and defaults to "no" with no TTY attached,
  # silently leaving the actual filtering hook uninstalled.
  rtk init -g --auto-patch || true
  echo "rtk is active — restart your AI coding tool (e.g. Claude Code) for the hook to take effect."
else
  echo "Could not install rtk automatically; skipping (not required for the harness CLI itself)." >&2
  echo "Install it manually from https://github.com/rtk-ai/rtk if you want it." >&2
fi

# --- Establishing the harness base ---------------------------------------
# core/, themis/, atlas/, specs/ plus the initial guardrails and
# constitution — compiled directly into this script so none of it depends
# on any CLI being installed. Everything here is create-only: if a file
# already exists (e.g. someone edited or approved it), it's left alone.
echo
echo "Establishing the harness base (folders, guardrails, constitution) ..."

mkdir -p core/memory themis atlas specs

if [ ! -f themis/adr-required.md ]; then
  cat > themis/adr-required.md <<'GUARDRAIL_EOF'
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
GUARDRAIL_EOF
fi

if [ ! -f themis/commit-format.md ]; then
  cat > themis/commit-format.md <<'GUARDRAIL_EOF'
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
GUARDRAIL_EOF
fi

if [ ! -f themis/large-diff-warning.md ]; then
  cat > themis/large-diff-warning.md <<'GUARDRAIL_EOF'
# Guardrail: Flag unusually large diffs

**Status:** Applies globally, the same way for every project using this harness.

## Guardrail

Warn when a single change touches an unusually large number of lines
(roughly 400+); consider splitting it into smaller, reviewable changes.

## Rationale

Large diffs are harder to review and more likely to hide bugs.

## Enforcement

Soft instruction only — no automated check runs this.
GUARDRAIL_EOF
fi

if [ ! -f core/memory/constitution.md ]; then
  cat > core/memory/constitution.md <<'CONSTITUTION_EOF'
---
requires_tests: true
version: 1
---
# __PROJECT_NAME__ Constitution

## Principles

1. **Specify before you build.** Every feature ships from an approved spec, plan, and task list before implementation begins.
2. **No unresolved unknowns.** [NEEDS CLARIFICATION] markers must be resolved before a spec can move to planning.
3. **Tests travel with code.** Source changes are expected to ship with matching test changes.
4. **The verdict is binding.** Verdict failures block commits and CI. Gates are adjusted deliberately, never bypassed silently.
5. **Guardrails first.** Always search and use the skills and guardrails present in `themis/` before acting — this avoids repeating known bugs, avoids rework, and keeps the code clean and testable.
6. **Atlas is the source of truth.** Atlas must be used as RAG for decision-making when creating, analyzing, and implementing specs.
7. **Scope discipline.** Never change code outside the current task's scope without explicit authorization, and never change code without a task backing it.

## Amendment process

Amendments are made by editing this file directly, then approving the change deliberately (never self-declared by an assistant).
CONSTITUTION_EOF
  PROJECT_NAME=$(basename "$(pwd)")
  sed "s/__PROJECT_NAME__/$PROJECT_NAME/g" core/memory/constitution.md > core/memory/constitution.md.tmp \
    && mv core/memory/constitution.md.tmp core/memory/constitution.md
  echo "Drafted core/memory/constitution.md for '$PROJECT_NAME' — review before treating it as approved."
fi

echo
echo "Done. Open a new terminal (or reload your shell profile) to use the installed CLI."
