from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from gauntlet import plugins


def _refuse(args, cwd, timeout):
    return plugins.RunResult(127, "", "not run in tests")


@pytest.fixture(autouse=True)
def _no_real_installs(monkeypatch, tmp_path_factory):
    """`gauntlet init` installs plugins and runtimes; no test may do that for real.

    Unless a test passes its own `env`, init sees an empty PATH and an empty
    home, and every command it tries "fails" without running.
    """
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setattr(
        plugins.Env, "real", classmethod(lambda cls: cls(run=_refuse, which=lambda name: None, windows=False, home=home))
    )


def init_git_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
    (root / "README.md").write_text("initial\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "initial commit"], cwd=root, check=True)


def stage(root: Path, path: Path) -> None:
    subprocess.run(["git", "add", str(path.relative_to(root))], cwd=root, check=True)
