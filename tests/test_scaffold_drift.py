"""This repo consumes its own scaffold: every managed file must equal its committed copy.

Managed files are edited in ``src/gauntlet/scaffold/managed/`` and then
refreshed into this repo by ``gauntlet init``; a hand edit to the copy here
(or a scaffold edit nobody re-applied) fails this test. Git hooks are excluded:
``.git/`` is not versioned.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from gauntlet.scaffolding import HOOKS_DIR, MANAGED, iter_scaffold

REPO_ROOT = Path(__file__).resolve().parent.parent

MANAGED_FILES = [
    f for f in iter_scaffold() if f.ownership == MANAGED and f.target.parts[0] != HOOKS_DIR
]


def drifted(root: Path) -> list[str]:
    return [
        str(f.target)
        for f in MANAGED_FILES
        if not (root / f.target).is_file() or (root / f.target).read_bytes() != f.content
    ]


def test_there_are_managed_files_to_check() -> None:
    assert len(MANAGED_FILES) >= 17


@pytest.mark.parametrize("scaffold_file", MANAGED_FILES, ids=lambda f: str(f.target))
def test_managed_file_matches_committed_copy(scaffold_file) -> None:
    committed = REPO_ROOT / scaffold_file.target
    assert committed.is_file(), f"{scaffold_file.target} is missing — run `gauntlet init`"
    assert committed.read_bytes() == scaffold_file.content, (
        f"{scaffold_file.target} differs from src/gauntlet/scaffold/managed/ — edit the "
        "scaffold copy, then run `gauntlet init` to refresh this one"
    )


def test_drift_check_catches_a_hand_edited_wrapper(tmp_path: Path) -> None:
    for f in MANAGED_FILES:
        (tmp_path / f.target).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f.target).write_bytes(f.content)
    assert drifted(tmp_path) == []

    wrapper = tmp_path / ".claude/commands/gauntlet-plan.md"
    wrapper.write_text(wrapper.read_text(encoding="utf-8") + "hand edit\n", encoding="utf-8")

    assert drifted(tmp_path) == [".claude/commands/gauntlet-plan.md"]
