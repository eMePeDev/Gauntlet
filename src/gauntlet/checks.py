"""Run one of the project's own checks: a shell command judged by its exit code.

Knows nothing about the project or its configuration. See docs/ENGINE.md's
`project-checks` gate for the contract.
"""

from __future__ import annotations

import os
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path

OUTPUT_LINES = 20

# Set for every check to the roots whose checks are running, so that a check
# which runs its own project's verdict is refused instead of looping.
ROOTS_ENV = "GAUNTLET_CHECKS_ROOT"

# What `git rev-parse --local-env-vars` lists. Git exports some of these to a
# hook (GIT_DIR, on a push from a worktree); a test suite that makes temporary
# repositories would inherit them and act on the real repository instead.
GIT_LOCAL_ENV = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_PARAMETERS",
    "GIT_DIR",
    "GIT_GRAFT_FILE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_INTERNAL_SUPER_PREFIX",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_OBJECT_DIRECTORY",
    "GIT_PREFIX",
    "GIT_REPLACE_REF_BASE",
    "GIT_SHALLOW_FILE",
    "GIT_WORK_TREE",
)


@dataclass(frozen=True)
class CheckResult:
    name: str
    exit_code: int | None  # None: ended by the time limit, or never started
    problem: str  # "" when it passed
    output: str = ""  # its last lines, stdout and stderr together

    @property
    def passed(self) -> bool:
        return not self.problem


def running_roots() -> list[str]:
    return [root for root in os.environ.get(ROOTS_ENV, "").split(os.pathsep) if root]


def _environment(cwd: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key not in GIT_LOCAL_ENV}
    env[ROOTS_ENV] = os.pathsep.join([*running_roots(), str(cwd.resolve())])
    return env


def _end_tree(process: subprocess.Popen) -> None:
    """End the shell and everything it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
        return
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_check(name: str, command: str, cwd: Path, timeout: float) -> CheckResult:
    try:
        process = subprocess.Popen(
            command,
            shell=True,  # a command line the project's owner wrote, trusted like a Makefile
            cwd=cwd,
            env=_environment(cwd),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=os.name != "nt",
        )
    except OSError as exc:
        return CheckResult(name, None, f"could not start: {exc}")
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _end_tree(process)
        output, _ = process.communicate()
        return CheckResult(name, None, f"exceeded the limit of {timeout:g}s", _tail(output))
    except BaseException:  # Ctrl-C: the check is in its own session and would keep running
        _end_tree(process)
        raise
    problem = f"exit code {process.returncode}" if process.returncode else ""
    return CheckResult(name, process.returncode, problem, _tail(output))


def _tail(output: str) -> str:
    return "\n".join(output.rstrip().splitlines()[-OUTPUT_LINES:])
