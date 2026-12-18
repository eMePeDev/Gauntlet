"""Unit tests for the pure import-boundary functions (architecture-rules FR2)."""

from __future__ import annotations

from gauntlet.boundaries import AddedLine, check, extract_imports, layer_of, resolve, validate

PARAMS = {
    "layers": {
        "domain": ["src/app/domain/*"],
        "infrastructure": ["src/app/infra/*"],
    },
    "forbidden": {"domain": ["infrastructure"]},
    "python_roots": ["src"],
}


def test_extract_plain_imports() -> None:
    assert extract_imports("a.py", "import os") == ["os"]
    assert extract_imports("a.py", "import app.infra.db as db, sys") == ["app.infra.db", "sys"]
    assert extract_imports("a.py", "    import json  # comment") == ["json"]


def test_extract_from_imports_include_each_name() -> None:
    assert extract_imports("a.py", "from app.infra import db, cache as c") == [
        "app.infra",
        "app.infra.db",
        "app.infra.cache",
    ]
    assert extract_imports("a.py", "from app.infra.db import (") == ["app.infra.db"]
    assert extract_imports("a.py", "from app.infra.db import (Session,") == ["app.infra.db", "app.infra.db.Session"]
    assert extract_imports("a.py", "from . import sibling") == [".", ".sibling"]
    assert extract_imports("a.py", "from ..infra import db") == ["..infra", "..infra.db"]
    assert extract_imports("a.py", "from x import *") == ["x"]


def test_extract_ignores_non_imports_and_other_languages() -> None:
    assert extract_imports("a.py", "x = 1  # import os") == []
    assert extract_imports("a.py", "important = True") == []
    assert extract_imports("notes.md", "import os") == []


def test_resolve_absolute_with_roots() -> None:
    assert resolve("src/app/domain/order.py", "app.infra.db", PARAMS) == [
        "app/infra/db.py",
        "app/infra/db/__init__.py",
        "src/app/infra/db.py",
        "src/app/infra/db/__init__.py",
    ]


def test_resolve_relative() -> None:
    assert resolve("src/app/domain/order.py", ".money", PARAMS) == [
        "src/app/domain/money.py",
        "src/app/domain/money/__init__.py",
    ]
    assert resolve("src/app/domain/order.py", "..infra.db", PARAMS) == [
        "src/app/infra/db.py",
        "src/app/infra/db/__init__.py",
    ]
    assert resolve("src/app/domain/order.py", ".", PARAMS) == ["src/app/domain/__init__.py"]


def test_layer_of_matches_first_glob() -> None:
    assert layer_of("src/app/domain/order.py", PARAMS["layers"]) == "domain"
    assert layer_of("src/app/infra/sub/db.py", PARAMS["layers"]) == "infrastructure"
    assert layer_of("src/app/main.py", PARAMS["layers"]) is None


def test_check_reports_forbidden_imports_only() -> None:
    files = {"src/app/infra/db.py", "src/app/domain/money.py"}
    added = [
        AddedLine("src/app/domain/order.py", 3, "from app.infra.db import Session"),
        AddedLine("src/app/domain/order.py", 4, "from .money import Money"),
        AddedLine("src/app/domain/order.py", 5, "import os"),
        AddedLine("src/app/main.py", 1, "from app.infra.db import Session"),
        AddedLine("src/app/infra/db.py", 1, "from app.domain.money import Money"),
    ]
    assert check(added, PARAMS, exists=files.__contains__) == [
        "src/app/domain/order.py:3: domain imports infrastructure (from app.infra.db import Session)"
    ]


def test_check_relative_import_reaching_forbidden_layer() -> None:
    files = {"src/app/infra/db.py"}
    added = [AddedLine("src/app/domain/order.py", 7, "from ..infra import db")]
    assert check(added, PARAMS, exists=files.__contains__) == [
        "src/app/domain/order.py:7: domain imports infrastructure (from ..infra import db)"
    ]


def test_validate_accepts_good_params() -> None:
    assert validate(PARAMS) is None


def test_validate_names_the_problem() -> None:
    assert "layers" in validate({"forbidden": {}})
    assert "layer 'domain'" in validate({"layers": {"domain": "src/*"}, "forbidden": {}})
    assert "forbidden" in validate({"layers": {"domain": ["src/*"]}})
    assert "unknown layer 'web'" in validate({"layers": {"domain": ["src/*"]}, "forbidden": {"web": []}})
    assert "unknown layer 'infra'" in validate({"layers": {"domain": ["src/*"]}, "forbidden": {"domain": ["infra"]}})
    assert "python_roots" in validate({**PARAMS, "python_roots": "src"})
    assert "aliases" in validate({**PARAMS, "aliases": ["@"]})
    assert validate("nope") == "params must be a mapping"
