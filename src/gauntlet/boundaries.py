"""Import-boundary checks for the `import_boundaries` rule kind.

Pure functions: no git, no file reads. The caller (gates.py) supplies the
added lines and, optionally, an `exists` predicate for candidate paths.
See docs/ENGINE.md's `gauntlet verdict` section for the contract.
"""

from __future__ import annotations

import fnmatch
import posixpath
import re
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class AddedLine:
    path: str
    line: int
    text: str


_PY_SUFFIXES = (".py", ".pyi")
_PY_IMPORT = re.compile(r"^\s*import\s+([\w.][\w.\s,]*?)\s*(?:#.*)?$")
_PY_FROM = re.compile(r"^\s*from\s+(\.+[\w.]*|[\w.]+)\s+import\s+(.*)$")
_NAME = re.compile(r"[A-Za-z_]\w*")

_JS_SUFFIXES = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
_JS_PATTERNS = [
    re.compile(r"\bfrom\s+[\"']([^\"']+)[\"']"),
    re.compile(r"^\s*import\s+[\"']([^\"']+)[\"']"),
    re.compile(r"\brequire\(\s*[\"']([^\"']+)[\"']\s*\)"),
    re.compile(r"\bimport\(\s*[\"']([^\"']+)[\"']\s*\)"),
]

_JVM_SUFFIXES = (".java", ".kt", ".kts")
_JVM_IMPORT = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+?(?:\.\*)?)\s*(?:\bas\s+\w+)?\s*;?\s*(?://.*)?$")


def _language(path: str) -> str | None:
    if path.endswith(_PY_SUFFIXES):
        return "python"
    if path.endswith(_JS_SUFFIXES):
        return "js"
    if path.endswith(_JVM_SUFFIXES):
        return "jvm"
    return None


def _python_imports(text: str) -> list[str]:
    match = _PY_IMPORT.match(text)
    if match:
        specs = []
        for part in match.group(1).split(","):
            name = part.strip().split()[0] if part.strip() else ""
            if name:
                specs.append(name)
        return specs
    match = _PY_FROM.match(text)
    if not match:
        return []
    module, names = match.group(1), match.group(2).split("#", 1)[0]
    specs = [module]
    separator = "" if module.endswith(".") else "."
    for part in names.strip().lstrip("(").split(","):
        words = part.split()
        if words and _NAME.fullmatch(words[0]):
            specs.append(f"{module}{separator}{words[0]}")
    return specs


def _js_imports(text: str) -> list[str]:
    specs: list[str] = []
    for pattern in _JS_PATTERNS:
        for match in pattern.finditer(text):
            if match.group(1) not in specs:
                specs.append(match.group(1))
    return specs


def extract_imports(path: str, text: str) -> list[str]:
    """Import specifiers found on one line of `path` (empty for unsupported files)."""
    language = _language(path)
    if language == "python":
        return _python_imports(text)
    if language == "js":
        return _js_imports(text)
    if language == "jvm":
        match = _JVM_IMPORT.match(text)
        return [match.group(1)] if match else []
    return []


def _python_candidates(path: str, spec: str, params: dict) -> list[str]:
    if spec.startswith("."):
        dots = len(spec) - len(spec.lstrip("."))
        rest = spec[dots:]
        base = posixpath.dirname(path)
        for _ in range(dots - 1):
            base = posixpath.dirname(base)
        module = posixpath.join(base, rest.replace(".", "/")) if rest else base
        module = posixpath.normpath(module) if module else ""
        if module in ("", "."):
            return ["__init__.py"] if not rest else []
        if not rest:
            return [f"{module}/__init__.py"]
        return [f"{module}.py", f"{module}/__init__.py"]
    module = spec.replace(".", "/")
    candidates = []
    for root in ["", *params.get("python_roots", [])]:
        prefix = root.strip("/") + "/" if root.strip("/") else ""
        candidates += [f"{prefix}{module}.py", f"{prefix}{module}/__init__.py"]
    return candidates


def _js_expand(base: str) -> list[str]:
    candidates = [base] + [base + suffix for suffix in _JS_SUFFIXES]
    stem, suffix = posixpath.splitext(base)
    if suffix in (".js", ".jsx", ".mjs", ".cjs"):
        candidates += [stem + ".ts", stem + ".tsx"]
    return candidates + [f"{base}/index{suffix}" for suffix in _JS_SUFFIXES]


def _js_candidates(path: str, spec: str, params: dict) -> list[str]:
    if spec.startswith(("./", "../")) or spec in (".", ".."):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(path), spec))
        return [] if base.startswith("../") or base == ".." else _js_expand(base)
    aliases = params.get("aliases", {})
    for prefix in sorted(aliases, key=len, reverse=True):
        if spec.startswith(prefix):
            target = aliases[prefix].rstrip("/") + "/" + spec[len(prefix) :].lstrip("/")
            return _js_expand(posixpath.normpath(target))
    return []


def _jvm_candidates(spec: str, params: dict) -> list[str]:
    parts = spec.split(".")
    if parts[-1] == "*":
        classes, package = [], parts[:-1]
    else:
        classes, package = [parts], parts[:-1]
        # `import static a.b.C.member` and nested classes: the class file is a prefix.
        classes += [parts[:i] for i in range(len(parts) - 1, 1, -1)]
    candidates = []
    for root in ["", *params.get("jvm_roots", [])]:
        prefix = root.strip("/") + "/" if root.strip("/") else ""
        for names in classes:
            stem = prefix + "/".join(names)
            candidates += [stem + ".java", stem + ".kt"]
        if package:
            candidates.append(prefix + "/".join(package) + "/")
    return candidates


def resolve(path: str, spec: str, params: dict) -> list[str]:
    """Candidate repository paths an import in `path` may refer to.

    A candidate ending in `/` is a folder (a JVM package).
    """
    language = _language(path)
    if language == "python":
        return _python_candidates(path, spec, params)
    if language == "js":
        return _js_candidates(path, spec, params)
    if language == "jvm":
        return _jvm_candidates(spec, params)
    return []


def layer_of(path: str, layers: dict) -> str | None:
    """The first layer one of whose globs matches `path`."""
    for layer, globs in layers.items():
        if any(fnmatch.fnmatch(path, glob) for glob in globs):
            return layer
    return None


def check(added: list[AddedLine], params: dict, exists: Callable[[str], bool] = lambda path: True) -> list[str]:
    """One message per forbidden layer reached from an added line."""
    layers, forbidden = params["layers"], params["forbidden"]
    violations = []
    for item in added:
        source = layer_of(item.path, layers)
        if source is None or not forbidden.get(source):
            continue
        reached: list[str] = []
        for spec in extract_imports(item.path, item.text):
            for candidate in resolve(item.path, spec, params):
                if not exists(candidate):
                    continue
                target = layer_of(candidate, layers)
                if target in forbidden[source] and target not in reached:
                    reached.append(target)
                break
        for target in reached:
            violations.append(f"{item.path}:{item.line}: {source} imports {target} ({item.text.strip()})")
    return violations


def _is_str_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def validate(params: object) -> str | None:
    """A description of what is wrong with the rule's params, or None."""
    if not isinstance(params, dict):
        return "params must be a mapping"
    layers = params.get("layers")
    if not isinstance(layers, dict) or not layers:
        return "'layers' must be a non-empty mapping of layer name to a list of globs"
    for layer, globs in layers.items():
        if not _is_str_list(globs) or not globs:
            return f"layer {layer!r} must map to a non-empty list of globs"
    forbidden = params.get("forbidden")
    if not isinstance(forbidden, dict):
        return "'forbidden' must be a mapping of layer name to a list of layer names"
    for layer, targets in forbidden.items():
        if layer not in layers:
            return f"'forbidden' names unknown layer {layer!r}"
        if not _is_str_list(targets):
            return f"'forbidden.{layer}' must be a list of layer names"
        for target in targets:
            if target not in layers:
                return f"'forbidden.{layer}' names unknown layer {target!r}"
    for key in ("python_roots", "jvm_roots"):
        if key in params and not _is_str_list(params[key]):
            return f"'{key}' must be a list of folders"
    aliases = params.get("aliases", {})
    if not isinstance(aliases, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in aliases.items()):
        return "'aliases' must be a mapping of prefix to folder"
    return None
