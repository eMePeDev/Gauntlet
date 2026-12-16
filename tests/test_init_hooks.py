from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.scaffolding import CREATED, REFRESHED, UNCHANGED, apply_scaffold

runner = CliRunner()

LEGACY_PRE_COMMIT = (
    b"#!/usr/bin/env sh\n"
    b"# Installed by scripts/install.sh \xe2\x80\x94 runs the guardrail verdict engine before allowing a commit.\n"
    b"gauntlet verdict --stage precommit\n"
)
FOREIGN_PRE_COMMIT = b"#!/bin/sh\nnpx lint-staged\n"


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    return root


def _statuses(report) -> dict[str, str]:
    return {path: status for status, path in report.entries}


def _write_hook(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    path.chmod(0o755)


def test_fresh_repo_gets_both_hooks_executable(tmp_path: Path) -> None:
    root = _repo(tmp_path)

    report = apply_scaffold(root, "demo")

    assert report.ok
    statuses = _statuses(report)
    for name, stage in (("pre-commit", "precommit"), ("pre-push", "prepush")):
        hook = root / ".git/hooks" / name
        assert statuses[f".git/hooks/{name}"] == CREATED
        content = hook.read_text(encoding="utf-8")
        assert "# Managed by gauntlet init" in content
        assert f"gauntlet verdict --stage {stage}" in content
        if os.name != "nt":
            assert os.access(hook, os.X_OK)


def test_second_run_leaves_hooks_unchanged(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    apply_scaffold(root, "demo")

    statuses = _statuses(apply_scaffold(root, "demo"))

    assert statuses[".git/hooks/pre-commit"] == UNCHANGED
    assert statuses[".git/hooks/pre-push"] == UNCHANGED


def test_legacy_installer_hooks_are_refreshed(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_hook(root / ".git/hooks/pre-commit", LEGACY_PRE_COMMIT)

    report = apply_scaffold(root, "demo")

    assert report.ok
    statuses = _statuses(report)
    assert statuses[".git/hooks/pre-commit"] == REFRESHED
    assert statuses[".git/hooks/pre-push"] == CREATED
    assert b"# Managed by gauntlet init" in (root / ".git/hooks/pre-commit").read_bytes()


@pytest.mark.parametrize("foreign_name", ["pre-commit", "pre-push"])
def test_foreign_hook_refuses_and_touches_neither_hook(tmp_path: Path, foreign_name: str) -> None:
    root = _repo(tmp_path)
    other_name = "pre-push" if foreign_name == "pre-commit" else "pre-commit"
    _write_hook(root / ".git/hooks" / foreign_name, FOREIGN_PRE_COMMIT)
    _write_hook(root / ".git/hooks" / other_name, LEGACY_PRE_COMMIT)

    report = apply_scaffold(root, "demo")

    assert not report.ok
    assert f".git/hooks/{foreign_name}" in report.errors[0]
    assert "gauntlet init --force" in report.errors[0]
    assert (root / ".git/hooks" / foreign_name).read_bytes() == FOREIGN_PRE_COMMIT
    assert (root / ".git/hooks" / other_name).read_bytes() == LEGACY_PRE_COMMIT
    # Everything else was still set up before the hook check failed.
    assert (root / "core/memory/constitution.md").exists()
    assert (root / "themis/rules/builtin/GR-adr-required.yaml").exists()


def test_force_replaces_foreign_hook(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_hook(root / ".git/hooks/pre-commit", FOREIGN_PRE_COMMIT)

    report = apply_scaffold(root, "demo", force=True)

    assert report.ok
    assert _statuses(report)[".git/hooks/pre-commit"] == REFRESHED
    assert b"# Managed by gauntlet init" in (root / ".git/hooks/pre-commit").read_bytes()


def test_no_git_repo_warns_and_succeeds(tmp_path: Path) -> None:
    report = apply_scaffold(tmp_path, "demo")

    assert report.ok
    assert any("not a git repository" in warning for warning in report.warnings)
    assert not (tmp_path / ".git").exists()


def test_subfolder_of_a_repo_skips_hooks(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    sub = root / "packages/app"
    sub.mkdir(parents=True)

    report = apply_scaffold(sub, "app")

    assert report.ok
    assert any("not at its root" in warning for warning in report.warnings)
    assert not (root / ".git/hooks/pre-commit").exists()


def test_core_hooks_path_is_honoured(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _git(root, "config", "core.hooksPath", ".husky")

    report = apply_scaffold(root, "demo")

    assert report.ok
    assert _statuses(report)[".husky/pre-commit"] == CREATED
    assert not (root / ".git/hooks/pre-commit").exists()


def test_core_hooks_path_with_foreign_hook_is_refused(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _git(root, "config", "core.hooksPath", ".husky")
    _write_hook(root / ".husky/pre-commit", FOREIGN_PRE_COMMIT)

    report = apply_scaffold(root, "demo")

    assert not report.ok
    assert ".husky/pre-commit" in report.errors[0]
    assert (root / ".husky/pre-commit").read_bytes() == FOREIGN_PRE_COMMIT


def test_worktree_hooks_go_to_the_shared_hooks_dir(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _git(root, "-c", "user.email=t@example.com", "-c", "user.name=T", "commit", "-q", "--allow-empty", "-m", "x")
    worktree = tmp_path / "wt"
    _git(root, "worktree", "add", "-q", str(worktree))

    report = apply_scaffold(worktree, "demo")

    assert report.ok
    assert (root / ".git/hooks/pre-commit").exists()


def test_cli_exit_codes_for_foreign_hook_and_force(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write_hook(root / ".git/hooks/pre-push", FOREIGN_PRE_COMMIT)

    refused = runner.invoke(app, ["init", "--path", str(root)])
    forced = runner.invoke(app, ["init", "--path", str(root), "--force"])

    assert refused.exit_code == 1
    assert "error: .git/hooks/pre-push" in refused.output
    assert forced.exit_code == 0, forced.output
