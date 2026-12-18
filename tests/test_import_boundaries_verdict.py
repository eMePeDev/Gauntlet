"""The `import_boundaries` rule kind through the verdict, on temp git repos (architecture-rules FR2)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from conftest import init_git_repo

from gauntlet.gates import added_lines
from gauntlet.verdict import run_verdict

RULE = """\
id: GR-layers
description: domain must not import infrastructure
kind: import_boundaries
default_strictness: hard
params:
  python_roots: ["src"]
  layers:
    domain: ["src/app/domain/*"]
    infrastructure: ["src/app/infra/*"]
  forbidden:
    domain: [infrastructure]
"""


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _repo(tmp_path: Path, rule: str = RULE) -> Path:
    init_git_repo(tmp_path)
    _write(tmp_path, "themis/rules/GR-layers.yaml", rule)
    _write(tmp_path, "src/app/__init__.py", "")
    _write(tmp_path, "src/app/infra/__init__.py", "")
    _write(tmp_path, "src/app/infra/db.py", "class Session: ...\n")
    _write(tmp_path, "src/app/domain/__init__.py", "")
    _write(tmp_path, "src/app/domain/order.py", "class Order: ...\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def _rule_result(root: Path, stage: str = "precommit"):
    return next(r for r in run_verdict(root, stage) if r.id == "GR-layers")


def test_forbidden_import_in_layered_file_blocks(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "src/app/domain/order.py", "import os\nfrom app.infra.db import Session\n\nclass Order: ...\n")
    _git(root, "add", "-A")

    result = _rule_result(root)

    assert result.blocking
    assert result.message == (
        "1 forbidden import(s): src/app/domain/order.py:2: domain imports infrastructure "
        "(from app.infra.db import Session)"
    )


def test_relative_import_resolves_to_its_layer(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "src/app/domain/order.py", "class Order: ...\nfrom ..infra import db\n")
    _git(root, "add", "-A")

    result = _rule_result(root)

    assert result.blocking
    assert "src/app/domain/order.py:2: domain imports infrastructure (from ..infra import db)" in result.message


def test_same_import_in_non_layered_file_passes(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "src/app/main.py", "from app.infra.db import Session\n")
    _git(root, "add", "-A")

    assert _rule_result(root).passed


def test_stdlib_and_third_party_imports_pass(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "src/app/domain/order.py", "import os\nimport yaml\nfrom dataclasses import dataclass\n")
    _git(root, "add", "-A")

    result = _rule_result(root)

    assert result.passed
    assert result.message == "no forbidden imports in added lines"


def test_old_violation_on_untouched_line_passes(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "src/app/domain/order.py", "from app.infra.db import Session\n\nclass Order: ...\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "old violation")
    _write(root, "src/app/domain/order.py", "from app.infra.db import Session\n\nclass Order:\n    total = 0\n")
    _git(root, "add", "-A")

    assert _rule_result(root).passed


def test_pure_rename_adds_no_lines(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "src/app/domain/order.py", "from app.infra.db import Session\n\nclass Order: ...\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "old violation")
    _git(root, "mv", "src/app/domain/order.py", "src/app/domain/purchase.py")

    assert added_lines(root, "staged") == []
    assert _rule_result(root).passed


def test_range_mode_checks_the_last_commit(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "src/app/domain/order.py", "from app.infra import db\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "violation")

    result = _rule_result(root, "ci")

    assert result.blocking
    assert "src/app/domain/order.py:1: domain imports infrastructure" in result.message


def test_malformed_params_fail_naming_the_problem(tmp_path: Path) -> None:
    root = _repo(tmp_path, RULE.replace("domain: [infrastructure]", "domain: [persistence]"))
    _write(root, "src/app/domain/order.py", "class Order: ...\nx = 1\n")
    _git(root, "add", "-A")

    result = _rule_result(root)

    assert result.blocking
    assert result.message == "Invalid import_boundaries params: 'forbidden.domain' names unknown layer 'persistence'"


def test_added_lines_positions(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "src/app/domain/order.py", "a = 1\nclass Order: ...\nb = 2\n++c\n")
    _git(root, "add", "-A")

    added = [(a.path, a.line, a.text) for a in added_lines(root, "staged")]

    assert added == [
        ("src/app/domain/order.py", 1, "a = 1"),
        ("src/app/domain/order.py", 3, "b = 2"),
        ("src/app/domain/order.py", 4, "++c"),
    ]


TS_RULE = """\
id: GR-layers
description: domain must not import infrastructure
kind: import_boundaries
default_strictness: hard
params:
  aliases: {"@/": "web/src/"}
  jvm_roots: ["src/main/kotlin"]
  layers:
    domain: ["web/src/domain/*", "src/main/kotlin/com/shop/domain/*"]
    infrastructure: ["web/src/infra/*", "src/main/kotlin/com/shop/infra/*"]
  forbidden:
    domain: [infrastructure]
"""


def _polyglot_repo(tmp_path: Path) -> Path:
    init_git_repo(tmp_path)
    _write(tmp_path, "themis/rules/GR-layers.yaml", TS_RULE)
    _write(tmp_path, "web/src/infra/db.ts", "export const db = {};\n")
    _write(tmp_path, "web/src/domain/order.ts", "export class Order {}\n")
    _write(tmp_path, "src/main/kotlin/com/shop/infra/Database.kt", "package com.shop.infra\nclass Session\n")
    _write(tmp_path, "src/main/kotlin/com/shop/domain/Order.kt", "package com.shop.domain\nclass Order\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def test_ts_relative_import_of_infra_blocks(tmp_path: Path) -> None:
    root = _polyglot_repo(tmp_path)
    _write(root, "web/src/domain/order.ts", "import { db } from '../infra/db';\nexport class Order {}\n")
    _git(root, "add", "-A")

    result = _rule_result(root)

    assert result.blocking
    assert "web/src/domain/order.ts:1: domain imports infrastructure (import { db } from '../infra/db';)" in result.message


def test_ts_package_import_passes_and_alias_blocks(tmp_path: Path) -> None:
    root = _polyglot_repo(tmp_path)
    _write(root, "web/src/domain/order.ts", "import React from 'react';\nexport class Order {}\n")
    _git(root, "add", "-A")
    assert _rule_result(root).passed

    _write(root, "web/src/domain/order.ts", "import React from 'react';\nimport { db } from '@/infra/db';\n")
    _git(root, "add", "-A")
    result = _rule_result(root)
    assert result.blocking
    assert "web/src/domain/order.ts:2: domain imports infrastructure" in result.message


def test_kotlin_infra_import_blocks_and_java_util_passes(tmp_path: Path) -> None:
    root = _polyglot_repo(tmp_path)
    order = "src/main/kotlin/com/shop/domain/Order.kt"
    _write(root, order, "package com.shop.domain\nimport java.util.UUID\nclass Order\n")
    _git(root, "add", "-A")
    assert _rule_result(root).passed

    _write(root, order, "package com.shop.domain\nimport java.util.UUID\nimport com.shop.infra.Session\nclass Order\n")
    _git(root, "add", "-A")
    result = _rule_result(root)
    assert result.blocking
    assert f"{order}:3: domain imports infrastructure (import com.shop.infra.Session)" in result.message
