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


JS = {
    "layers": {"domain": ["web/src/domain/*"], "infrastructure": ["web/src/infra/*"]},
    "forbidden": {"domain": ["infrastructure"]},
    "aliases": {"@/": "web/src/"},
}


def test_extract_js_forms() -> None:
    f = "web/src/domain/order.ts"
    assert extract_imports(f, 'import { db } from "../infra/db";') == ["../infra/db"]
    assert extract_imports(f, "import Db, * as all from '../infra/db'") == ["../infra/db"]
    assert extract_imports(f, "import type { Row } from '../infra/types';") == ["../infra/types"]
    assert extract_imports(f, "} from '../infra/db';") == ["../infra/db"]
    assert extract_imports(f, "import '../infra/polyfill';") == ["../infra/polyfill"]
    assert extract_imports(f, "export * from './money';") == ["./money"]
    assert extract_imports(f, "export { a } from './money'") == ["./money"]
    assert extract_imports(f, "const db = require('../infra/db');") == ["../infra/db"]
    assert extract_imports(f, "const m = await import('../infra/db');") == ["../infra/db"]
    assert extract_imports("a.jsx", "import React from 'react'") == ["react"]
    assert extract_imports("a.mjs", "const x = 1;") == []


def test_resolve_js_relative_tries_endings_and_index() -> None:
    candidates = resolve("web/src/domain/order.ts", "../infra/db", JS)
    assert candidates[0] == "web/src/infra/db"
    assert "web/src/infra/db.ts" in candidates
    assert "web/src/infra/db.tsx" in candidates
    assert "web/src/infra/db/index.ts" in candidates
    assert "web/src/infra/db.ts" in resolve("web/src/domain/order.ts", "../infra/db.js", JS)


def test_resolve_js_bare_specifiers_only_via_aliases() -> None:
    assert resolve("web/src/domain/order.ts", "react", JS) == []
    assert "web/src/infra/db.ts" in resolve("web/src/domain/order.ts", "@/infra/db", JS)


def test_check_js_relative_and_alias() -> None:
    files = {"web/src/infra/db.ts", "web/src/infra/index.ts"}
    added = [
        AddedLine("web/src/domain/order.ts", 1, "import { db } from '../infra/db';"),
        AddedLine("web/src/domain/order.ts", 2, "import { db } from '@/infra/db';"),
        AddedLine("web/src/domain/order.ts", 3, "import React from 'react';"),
        AddedLine("web/src/domain/order.ts", 4, "import x from '../infra';"),
    ]
    assert [v.split(": ", 1)[0] for v in check(added, JS, exists=files.__contains__)] == [
        "web/src/domain/order.ts:1",
        "web/src/domain/order.ts:2",
        "web/src/domain/order.ts:4",
    ]


JVM = {
    "layers": {
        "domain": ["src/main/kotlin/com/shop/domain/*"],
        "infrastructure": ["src/main/kotlin/com/shop/infra/*"],
    },
    "forbidden": {"domain": ["infrastructure"]},
    "jvm_roots": ["src/main/kotlin", "src/main/java"],
}


def test_extract_jvm_forms() -> None:
    assert extract_imports("A.java", "import com.shop.infra.Db;") == ["com.shop.infra.Db"]
    assert extract_imports("A.java", "import static com.shop.infra.Db.connect;") == ["com.shop.infra.Db.connect"]
    assert extract_imports("A.java", "import com.shop.infra.*;") == ["com.shop.infra.*"]
    assert extract_imports("A.kt", "import com.shop.infra.Db as Database") == ["com.shop.infra.Db"]
    assert extract_imports("A.kts", "import java.util.UUID") == ["java.util.UUID"]
    assert extract_imports("A.kt", "val important = 1") == []


def test_resolve_jvm_class_static_and_package() -> None:
    candidates = resolve("src/main/kotlin/com/shop/domain/Order.kt", "com.shop.infra.Db", JVM)
    assert "src/main/kotlin/com/shop/infra/Db.kt" in candidates
    assert "src/main/java/com/shop/infra/Db.java" in candidates
    assert candidates[-1] == "src/main/java/com/shop/infra/"
    static = resolve("A.java", "com.shop.infra.Db.connect", JVM)
    assert "src/main/java/com/shop/infra/Db.java" in static
    assert resolve("A.java", "com.shop.infra.*", JVM)[:1] == ["com/shop/infra/"]


def test_check_jvm_package_folder_and_stdlib() -> None:
    present = {"src/main/kotlin/com/shop/infra/", "src/main/kotlin/com/shop/infra/Database.kt"}
    added = [
        AddedLine("src/main/kotlin/com/shop/domain/Order.kt", 3, "import com.shop.infra.Session"),
        AddedLine("src/main/kotlin/com/shop/domain/Order.kt", 4, "import java.util.UUID"),
    ]
    assert check(added, JVM, exists=present.__contains__) == [
        "src/main/kotlin/com/shop/domain/Order.kt:3: domain imports infrastructure (import com.shop.infra.Session)"
    ]
