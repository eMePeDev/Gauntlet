"""The installers stay thin: install the CLI, then hand over to `gauntlet init`."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL_SH = REPO_ROOT / "scripts/install.sh"
INSTALL_PS1 = REPO_ROOT / "scripts/install.ps1"
SCRIPTS = [INSTALL_SH, INSTALL_PS1]

# Heredocs (sh) and here-strings (PowerShell) are how the old installers
# embedded file contents; writing into these folders is `init`'s job now.
EMBEDDED_CONTENT = re.compile(r"<<|@'|@\"")
SCAFFOLD_PATH = re.compile(r"""(^|[\s"'/\\])(themis|\.claude|core)[/\\]""")


@pytest.mark.parametrize("shell", ["sh", "dash", "bash"])
def test_install_sh_parses(shell: str) -> None:
    if shutil.which(shell) is None:
        pytest.skip(f"{shell} not installed")
    subprocess.run([shell, "-n", str(INSTALL_SH)], check=True)


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_installer_is_thin(script: Path) -> None:
    text = script.read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert len(text.splitlines()) < 100
    assert not EMBEDDED_CONTENT.search(code), "embeds file contents"
    assert not SCAFFOLD_PATH.search(code), "touches scaffold paths itself"
    assert "HARNESS_BIN" not in text
    assert re.search(r"init\s*(\nexit \$LASTEXITCODE\s*)?$", text.rstrip() + "\n"), "must end by running init"


def _fake_uv(tmp_path: Path, init_exit: int) -> tuple[Path, Path]:
    """A `uv` that logs its calls and installs a fake `gauntlet` that logs too."""
    bin_dir = tmp_path / "bin"
    tool_bin = tmp_path / "tool-bin"
    log = tmp_path / "calls.log"
    bin_dir.mkdir()
    tool_bin.mkdir()
    gauntlet = tool_bin / "gauntlet"
    gauntlet.write_text(
        f'#!/bin/sh\necho "gauntlet $*" >> "{log}"\n'
        f'[ "$1" = init ] && exit {init_exit}\nexit 0\n',
        encoding="utf-8",
    )
    uv = bin_dir / "uv"
    uv.write_text(
        f'#!/bin/sh\necho "uv $*" >> "{log}"\n'
        f'if [ "$1 $2" = "tool dir" ]; then\n'
        f'  if [ "${{3:-}}" = --bin ]; then echo "{tool_bin}"; else echo "{tmp_path}/tools"; fi\n'
        f"fi\nexit 0\n",
        encoding="utf-8",
    )
    rtk = bin_dir / "rtk"  # present, so the script never tries to download it
    rtk.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    for path in (gauntlet, uv, rtk):
        path.chmod(0o755)
    return bin_dir, log


def _run_installer(tmp_path: Path, script: Path, init_exit: int = 0) -> tuple[int, list[str]]:
    bin_dir, log = _fake_uv(tmp_path, init_exit)
    project = tmp_path / "project"
    project.mkdir()
    env = {**os.environ, "PATH": f"{bin_dir}:/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(tmp_path)}
    env.pop("HARNESS_SOURCE", None)
    result = subprocess.run(["sh", str(script)], cwd=project, env=env, capture_output=True, text=True)
    return result.returncode, log.read_text(encoding="utf-8").splitlines()


@pytest.mark.skipif(os.name == "nt", reason="POSIX installer")
def test_inside_a_checkout_installs_editable_then_runs_init(tmp_path: Path) -> None:
    code, calls = _run_installer(tmp_path, INSTALL_SH)

    assert code == 0
    assert f"uv tool install --editable --force {REPO_ROOT}" in calls
    assert calls[-2:] == ["gauntlet version", "gauntlet init"]


@pytest.mark.skipif(os.name == "nt", reason="POSIX installer")
def test_outside_a_checkout_installs_from_harness_source(tmp_path: Path) -> None:
    lone = tmp_path / "lone/scripts"
    lone.mkdir(parents=True)
    shutil.copy(INSTALL_SH, lone / "install.sh")

    code, calls = _run_installer(tmp_path, lone / "install.sh")

    assert code == 0
    assert "uv tool install --force https://github.com/eMePeDev/Gauntlet.git" in calls
    assert not any("--editable" in call for call in calls)
    assert calls[-1] == "gauntlet init"


@pytest.mark.skipif(os.name == "nt", reason="POSIX installer")
def test_installer_exits_with_init_status(tmp_path: Path) -> None:
    code, calls = _run_installer(tmp_path, INSTALL_SH, init_exit=1)

    assert code == 1
    assert calls[-1] == "gauntlet init"
