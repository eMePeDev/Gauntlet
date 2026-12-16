#!/usr/bin/env sh
# Gauntlet installer for macOS and Linux.
#
# Installs uv if missing (it brings its own Python, so nothing else needs to
# be on the machine), best-effort installs rtk, installs the `gauntlet` CLI,
# then runs `gauntlet init` in the current directory and exits with its
# status. Everything `init` writes ships inside the CLI package itself
# (src/gauntlet/scaffold/), so this script carries no file contents.
#
# Usage (from the project to set up):
#   /path/to/Gauntlet/scripts/install.sh       # CLI from that checkout, editable
#   HARNESS_SOURCE=<git-url-or-path> install.sh # CLI from elsewhere
set -eu

HARNESS_SOURCE="${HARNESS_SOURCE:-https://github.com/eMePeDev/Gauntlet.git}"
CHECKOUT="$(cd "$(dirname "$0")/.." && pwd)"

fetch() {
  if command -v curl >/dev/null 2>&1; then
    curl -LsSf "$1"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- "$1"
  else
    echo "Neither 'curl' nor 'wget' is available to download $1." >&2
    echo "Install one of them (e.g. 'sudo apt-get install -y curl') and re-run." >&2
    return 1
  fi
}

# --- uv ---------------------------------------------------------------------
if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found — installing it from https://astral.sh/uv ..."
  fetch https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi
if ! command -v uv >/dev/null 2>&1; then
  echo "Could not find 'uv' after installing it. Open a new terminal and re-run." >&2
  exit 1
fi

# --- rtk (optional token filter; never fails this script) --------------------
if ! command -v rtk >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then
    brew install rtk || true
  else
    fetch https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh | sh || true
  fi
fi
if command -v rtk >/dev/null 2>&1; then
  # --auto-patch: without a TTY, plain `rtk init -g` silently declines.
  rtk init -g --auto-patch >/dev/null 2>&1 || true
else
  echo "rtk not installed (optional): https://github.com/rtk-ai/rtk" >&2
fi

# --- gauntlet CLI ------------------------------------------------------------
# Inside a Gauntlet checkout, install it editable so the CLI (and the git
# hooks that call it) always run this checkout's source.
if grep -q '^name = "gauntlet-sdd"' "$CHECKOUT/pyproject.toml" 2>/dev/null; then
  echo "Installing the gauntlet CLI from this checkout (editable): $CHECKOUT"
  uv tool install --editable --force "$CHECKOUT"
else
  echo "Installing the gauntlet CLI from: $HARNESS_SOURCE"
  uv tool install --force "$HARNESS_SOURCE"
fi
uv tool update-shell >/dev/null 2>&1 || true

# macOS can set the `hidden` flag on .pth files, and Python 3.13+ skips
# hidden .pth files: `gauntlet` then dies with ModuleNotFoundError. Best-effort;
# the smoke test below catches what this misses.
if [ "$(uname -s)" = "Darwin" ]; then
  for pth in "$(uv tool dir)"/gauntlet-sdd/lib/python*/site-packages/*.pth; do
    if [ -e "$pth" ]; then
      chflags nohidden "$pth" || echo "Could not clear the hidden flag on $pth" >&2
    fi
  done
fi

# `uv tool update-shell` only affects new shells: call the binary by path.
GAUNTLET="$(uv tool dir --bin)/gauntlet"
if [ ! -x "$GAUNTLET" ]; then
  echo "The install finished but $GAUNTLET is missing." >&2
  exit 1
fi
if ! "$GAUNTLET" version; then
  echo "$GAUNTLET is installed but does not run; see the error above." >&2
  exit 1
fi

echo
"$GAUNTLET" init
