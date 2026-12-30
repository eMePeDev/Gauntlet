"""Verdict gate logic — the 5 built-in hard gates plus rule-pack evaluators.

A gate or evaluator returns whether it passed and a message; `None` instead
of a bool means it checked nothing, which the report shows as guidance.
See docs/ENGINE.md's `gauntlet verdict` section for the exact contract.
"""

from __future__ import annotations

import fnmatch
import re
import subprocess
from pathlib import Path

from gauntlet import boundaries
from gauntlet.boundaries import AddedLine
from gauntlet import toth
from gauntlet.checks import CheckResult, run_check, running_roots
from gauntlet.config import CONFIG_FILE, GauntletConfig
from gauntlet.layout import CORE_DIR, SPECS_DIR, TOTH_DIR
from gauntlet.rules import RuleDefinition
from gauntlet.state import DOCUMENT_OF_PHASE, PHASE_OF_NAME, STATE_FILE, ProjectState, approval_hash
from gauntlet.templates import CLARIFY_MARKER

_EXCLUDED_EXTENSIONS = {".md", ".toml", ".lock", ".json", ".yaml", ".yml"}
_EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
_RANGE_CANDIDATES = ["@{u}...HEAD", "HEAD~1..HEAD"]


def _run_git(root: Path, args: list[str], *, env: dict | None = None, timeout: float | None = None) -> str | None:
    """Output of `git -C root <args>`, or None when git fails or exceeds `timeout` seconds."""
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            env=env,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None
    return result.stdout if result.returncode == 0 else None


def _range(root: Path) -> str | None:
    """The range being published, or None when there is only the whole tree to look at."""
    for range_spec in _RANGE_CANDIDATES:
        if _run_git(root, ["diff", "--name-only", range_spec]) is not None:
            return range_spec
    return None


def changed_files(root: Path, mode: str) -> list[str]:
    if mode == "staged":
        args = ["diff", "--cached", "--name-only"]
    else:
        range_spec = _range(root)
        args = ["diff", "--name-only", range_spec] if range_spec else ["ls-files"]
    return [line for line in (_run_git(root, args) or "").splitlines() if line]


def _published_commits(root: Path) -> list[str]:
    """The non-merge commits of the range, newest first; the only commit when there is no range."""
    range_spec = _range(root)
    if range_spec is None:
        return (_run_git(root, ["rev-list", "--max-count=1", "HEAD"]) or "").split()
    # `...` in a diff means "since the merge base"; for commits that is `..`.
    return (_run_git(root, ["rev-list", "--no-merges", range_spec.replace("...", "..")]) or "").split()


def _diff(root: Path, mode: str, options: list[str]) -> str:
    diff = ["-c", "core.quotePath=false", "diff"]
    if mode == "staged":
        return _run_git(root, [*diff, "--cached", *options]) or ""
    range_spec = _range(root)
    target = [range_spec] if range_spec else [_EMPTY_TREE, "HEAD"]
    return _run_git(root, [*diff, *options, *target]) or ""


def diff_text(root: Path, mode: str) -> str:
    return _diff(root, mode, [])


_HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def _diff_path(header: str) -> str | None:
    path = header[4:].rstrip("\n")
    if path == "/dev/null":
        return None
    if path.startswith('"') and path.endswith('"'):
        path = path[1:-1]
    return path[2:] if path.startswith("b/") else path


def added_lines(root: Path, mode: str) -> list[AddedLine]:
    """Lines added by the change being checked, with their new position.

    Same range as `diff_text`; `-M` so a pure rename adds no lines.
    """
    output = _diff(root, mode, ["-U0", "-M", "--no-color", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/"])
    result: list[AddedLine] = []
    path: str | None = None
    old_left = new_left = 0
    line_no = 0
    for raw in output.split("\n"):
        if old_left or new_left:
            if raw.startswith("+"):
                if path is not None:
                    result.append(AddedLine(path, line_no, raw[1:]))
                line_no += 1
                new_left -= 1
            elif raw.startswith("-"):
                old_left -= 1
            continue
        if raw.startswith("+++ "):
            path = _diff_path(raw)
            continue
        hunk = _HUNK.match(raw)
        if hunk:
            old_left = int(hunk.group(1)) if hunk.group(1) is not None else 1
            new_left = int(hunk.group(3)) if hunk.group(3) is not None else 1
            line_no = int(hunk.group(2))
    return result


def is_source_file(path: str) -> bool:
    p = Path(path)
    if p.parts and p.parts[0] in ("core", ".git"):
        return False
    return p.suffix not in _EXCLUDED_EXTENSIONS


_START_A_FEATURE = (
    "run `gauntlet specify <feature-id>` and complete the phases through "
    "`gauntlet approve <feature-id>` first."
)


def _active_features(state: ProjectState) -> set[str]:
    return {
        fid for fid, feature in state.features.items() if feature.phase == "implement" and state.is_approved(fid, "tasks")
    }


def _state_at(root: Path, revision: str) -> ProjectState | None:
    """`core/state.json` as of `revision`: None when it did not exist, no features when unreadable."""
    text = _run_git(root, ["show", f"{revision}:./{CORE_DIR}/{STATE_FILE}"])
    if text is None:
        return None
    try:
        return ProjectState.parse(root, text)
    except (ValueError, KeyError, TypeError, AttributeError):
        return ProjectState(root=root)


def _commit_covered(root: Path, sha: str) -> bool:
    """Whether a feature was being implemented when `sha` was made.

    Its own state or its parent's may say so; a feature that reached `done`
    in this very commit counts too (a whole feature squashed into one).
    """
    here, before = _state_at(root, sha), _state_at(root, f"{sha}^")
    if here is None and before is None:
        return True  # older than the project's use of Gauntlet
    here, before = here or ProjectState(root=root), before or ProjectState(root=root)
    if _active_features(here) or _active_features(before):
        return True
    finished = {fid for fid, f in here.features.items() if f.phase == "done" and here.is_approved(fid, "tasks")}
    return any(fid not in before.features or before.features[fid].phase != "done" for fid in finished)


def gate_phase_order(root: Path, state: ProjectState, mode: str) -> tuple[bool, str]:
    if mode == "staged":
        if not any(is_source_file(f) for f in changed_files(root, mode)):
            return True, "no source changes to check"
        active = _active_features(state)
        if active:
            return True, f"in the implement phase: {', '.join(sorted(active))}"
        return False, f"Source changed but no feature is in the implement phase — {_START_A_FEATURE}"

    judged, uncovered = 0, []
    for sha in _published_commits(root):
        files = _run_git(root, ["-c", "core.quotePath=false", "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", sha])
        if not any(is_source_file(f) for f in (files or "").splitlines()):
            continue
        judged += 1
        if not _commit_covered(root, sha):
            uncovered.append((_run_git(root, ["log", "-1", "--format=%h %s", sha]) or sha).strip())
    if uncovered:
        return False, (
            f"{len(uncovered)} commit(s) changed source while no feature was in the implement phase: "
            f"{'; '.join(uncovered)} — {_START_A_FEATURE}"
        )
    if not judged:
        return True, "no source changes to check"
    return True, f"a feature was in the implement phase for each of {judged} source commit(s)"


def gate_clarifications_resolved(root: Path, state: ProjectState, mode: str) -> tuple[bool, str]:
    specs_dir = root / SPECS_DIR
    offenders = []
    if specs_dir.exists():
        for md_path in sorted(specs_dir.rglob("*.md")):
            if CLARIFY_MARKER in md_path.read_text(encoding="utf-8"):
                offenders.append(str(md_path.relative_to(root)))
    if offenders:
        return False, f"Unresolved [NEEDS CLARIFICATION] markers remain in: {', '.join(offenders)}"
    return True, "no unresolved [NEEDS CLARIFICATION] markers"


def _feature_has_checked_task(root: Path, feature_id: str) -> bool:
    tasks_path = root / SPECS_DIR / feature_id / "tasks.md"
    if tasks_path.exists() and "- [x]" in tasks_path.read_text(encoding="utf-8"):
        return True
    module_dir = root / SPECS_DIR / feature_id / "tasks"
    if module_dir.exists():
        for task_file in module_dir.rglob("task-*.md"):
            if "- [x]" in task_file.read_text(encoding="utf-8"):
                return True
    return False


def gate_task_diff_sync(root: Path, state: ProjectState, mode: str) -> tuple[bool, str]:
    files = changed_files(root, mode)
    if not any(is_source_file(f) for f in files):
        return True, "no source changes to check"
    stalled = [
        fid
        for fid, feature in state.features.items()
        if feature.phase == "implement" and not _feature_has_checked_task(root, fid)
    ]
    if stalled:
        return False, f"Feature(s) in implement phase with no checked-off tasks: {', '.join(stalled)}"
    return True, "every in-progress feature has at least one checked-off task"


def gate_constitution_compliance(root: Path, state: ProjectState, mode: str) -> tuple[bool, str]:
    constitution_path = root / CORE_DIR / "memory" / "constitution.md"
    if not constitution_path.exists():
        return True, "no constitution to enforce"
    front_matter, error = toth.parse_front_matter(constitution_path.read_text(encoding="utf-8"))
    if error:
        return False, f"{CORE_DIR}/memory/constitution.md: {error}"
    if not front_matter.get("requires_tests"):
        return True, "requires_tests is not set"
    files = changed_files(root, mode)
    if not any(is_source_file(f) for f in files):
        return True, "no source changes to check"
    if any("test" in f for f in files):
        return True, "a test path changed alongside source"
    return False, "Source changed but no changed path contains 'test' (constitution requires_tests: true)."


_SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"(?i)(api_key|secret|token|password)\s*[:=]\s*['\"]?[A-Za-z0-9/_.\-+=]{8,}"),
]


def gate_secret_scan(root: Path, state: ProjectState, mode: str) -> tuple[bool, str]:
    for line in diff_text(root, mode).splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        if any(pattern.search(line) for pattern in _SECRET_PATTERNS):
            return False, "A likely credential pattern was found in the diff."
    return True, "no likely credentials found"


def gate_approved_documents(root: Path, state: ProjectState, mode: str) -> tuple[bool, str]:
    name_of = {phase: name for name, phase in PHASE_OF_NAME.items()}
    judged, unjudged, changed = 0, 0, []
    for fid, feature in state.features.items():
        if feature.phase == "done":
            continue
        for phase, document in DOCUMENT_OF_PHASE.items():
            artifact = feature.artifacts.get(phase)
            if artifact is None or not artifact.approved:
                continue
            if artifact.approved_hash is None:
                unjudged += 1
                continue
            judged += 1
            path = root / SPECS_DIR / fid / document
            what = "changed" if path.exists() else "deleted"
            if what == "deleted" or approval_hash(phase, path.read_text(encoding="utf-8")) != artifact.approved_hash:
                changed.append(f"{SPECS_DIR}/{fid}/{document} {what} (`gauntlet reapprove {fid} {name_of[phase]}`)")
    if changed:
        return False, (
            f"Approved document(s) no longer as approved: {'; '.join(changed)} — restore the approved text, or have "
            "the user review the change and approve it with that command."
        )
    note = f"; {unjudged} approval(s) recorded without a hash were not checked" if unjudged else ""
    return True, f"{judged} approved document(s) unchanged{note}"


DEFAULT_CHECK_TIMEOUT_SECONDS = 600


def _checks_problem(config: GauntletConfig) -> str | None:
    """What is wrong with `[checks]` or its time limit, naming the key."""
    if config.checks is not None and not isinstance(config.checks, dict):
        return "checks must be a table of name = command"
    for name, command in (config.checks or {}).items():
        if not isinstance(command, str) or not command.strip():
            return f"[checks] {name} must be a non-empty command line"
    limit = config.check_timeout_seconds
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, (int, float)) or limit <= 0):
        return "[verdict] check_timeout_seconds must be a number above 0"
    return None


def _describe_check(result: CheckResult) -> str:
    lines = [f"{result.name}: {result.problem}", *(f"    {line}" for line in result.output.splitlines())]
    return "\n".join(lines)


def gate_project_checks(root: Path, state: ProjectState, mode: str) -> tuple[bool | None, str]:
    config = GauntletConfig.load(root)
    problem = _checks_problem(config)
    if problem:
        return False, f"{CONFIG_FILE}: {problem}"
    if not config.checks:
        return None, f"no checks declared under [checks] in {CONFIG_FILE}"
    names = ", ".join(config.checks)
    if mode == "staged":
        return None, f"not run at this stage; push and `gauntlet done` run: {names}"
    if str(root.resolve()) in running_roots():
        return False, "a check runs this project's own verdict, which would run the checks again"
    timeout = config.check_timeout_seconds or DEFAULT_CHECK_TIMEOUT_SECONDS
    results = [run_check(name, command, root, timeout) for name, command in config.checks.items()]
    dirty = bool(_run_git(root, ["status", "--porcelain"]))
    note = " (including uncommitted changes in the working tree)" if dirty else ""
    failed = [result for result in results if not result.passed]
    if failed:
        return False, f"{len(failed)} of {len(results)} check(s) failed{note}:\n" + "\n".join(map(_describe_check, failed))
    return True, f"passed: {names}{note}"


def _evaluate_commit_message_pattern(root: Path, rule: RuleDefinition, mode: str) -> tuple[bool, str]:
    pattern = rule.params.get("pattern", "")
    subject = (_run_git(root, ["log", "-1", "--format=%s"]) or "").strip()
    if pattern and not re.match(pattern, subject):
        return False, f"Commit message {subject!r} doesn't match pattern {pattern!r}."
    return True, "commit message matches pattern"


def _evaluate_path_requires_companion(root: Path, rule: RuleDefinition, mode: str) -> tuple[bool, str]:
    files = changed_files(root, mode)
    trigger_globs = rule.params.get("trigger_globs", [])
    companion_glob = rule.params.get("companion_glob", "")
    triggered = any(fnmatch.fnmatch(f, glob) for f in files for glob in trigger_globs)
    if not triggered:
        return True, "no trigger paths changed"
    if any(fnmatch.fnmatch(f, companion_glob) for f in files):
        return True, "companion path present"
    return False, f"Changed a trigger path but no file matched companion glob {companion_glob!r}."


def _evaluate_diff_size_limit(root: Path, rule: RuleDefinition, mode: str) -> tuple[bool, str]:
    max_lines = rule.params.get("max_changed_lines")
    if max_lines is None:
        return True, "no max_changed_lines configured"
    changed_lines = sum(
        1
        for line in diff_text(root, mode).splitlines()
        if (line.startswith("+") and not line.startswith("+++"))
        or (line.startswith("-") and not line.startswith("---"))
    )
    if changed_lines > max_lines:
        return False, f"Diff changes {changed_lines} lines, exceeding the limit of {max_lines}."
    return True, f"diff changes {changed_lines} lines, within the limit"


def _evaluate_import_boundaries(root: Path, rule: RuleDefinition, mode: str) -> tuple[bool, str]:
    problem = boundaries.validate(rule.params)
    if problem:
        return False, f"Invalid import_boundaries params: {problem}"
    def exists(path: str) -> bool:
        return (root / path).is_dir() if path.endswith("/") else (root / path).is_file()

    violations = boundaries.check(added_lines(root, mode), rule.params, exists=exists)
    if violations:
        return False, f"{len(violations)} forbidden import(s): " + "; ".join(violations)
    return True, "no forbidden imports in added lines"


_NO_TOTH = "no toth/ folder"


def _evaluate_toth_freshness(root: Path, rule: RuleDefinition, mode: str) -> tuple[bool, str]:
    if not (root / TOTH_DIR).is_dir():
        return True, _NO_TOTH
    files = changed_files(root, mode)
    code = [f for f in files if not f.startswith(f"{TOTH_DIR}/")]
    stale = [
        f"{flow.path} covers {', '.join(matched)}, changed without it"
        for flow, matched in toth.flows_covering(toth.load_flows(root), code)
        if flow.path not in files
    ]
    if stale:
        return False, "Mapped flow(s) may be stale: " + "; ".join(stale) + " — update the map, or confirm it still holds and refresh its verified_at, in this commit."
    return True, "no covered file changed without its flow document"


def _evaluate_toth_references(root: Path, rule: RuleDefinition, mode: str) -> tuple[bool, str]:
    if not (root / TOTH_DIR).is_dir():
        return True, _NO_TOTH
    flows = toth.load_flows(root)
    files = toth.project_files(root)
    problems = [problem for flow in flows for problem in toth.reference_problems(root, flow, files)]
    if problems:
        return False, f"{len(problems)} broken toth/ reference(s): " + "; ".join(problems)
    return True, f"every reference in {len(flows)} flow document(s) resolves"


def _evaluate_toth_index(root: Path, rule: RuleDefinition, mode: str) -> tuple[bool, str]:
    if not (root / TOTH_DIR).is_dir():
        return True, _NO_TOTH
    readme = root / TOTH_DIR / toth.README
    if not readme.is_file():
        return False, f"{TOTH_DIR}/{toth.README} is missing — `gauntlet init` creates it."
    text = readme.read_text(encoding="utf-8")
    updated = toth.replace_index_block(text, toth.render_index(root))
    if updated is None:
        return False, f"{TOTH_DIR}/{toth.README} has no single '{toth.INDEX_START}' / '{toth.INDEX_END}' pair."
    if updated != text:
        return False, f"{TOTH_DIR}/{toth.README} index is out of date — run `gauntlet toth index`."
    return True, "toth/README.md index is up to date"


_CHECKED_BOX = re.compile(r"^\s*- \[x\]")


def _evaluate_handoff_log(root: Path, rule: RuleDefinition, mode: str) -> tuple[bool, str]:
    checked: set[str] = set()
    for line in added_lines(root, mode):
        parts = line.path.split("/")
        if len(parts) == 3 and parts[0] == SPECS_DIR and parts[2] == "tasks.md" and _CHECKED_BOX.match(line.text):
            checked.add(parts[1])
    if not checked:
        return True, "no task was checked off"
    files = set(changed_files(root, mode))
    missing = [f"{SPECS_DIR}/{fid}/progress.md" for fid in sorted(checked) if f"{SPECS_DIR}/{fid}/progress.md" not in files]
    if missing:
        return False, f"Task(s) checked off without updating the handoff record: {', '.join(missing)}"
    return True, "the handoff record was updated with the checked task(s)"


_RULE_EVALUATORS = {
    "commit_message_pattern": _evaluate_commit_message_pattern,
    "path_requires_companion": _evaluate_path_requires_companion,
    "diff_size_limit": _evaluate_diff_size_limit,
    "import_boundaries": _evaluate_import_boundaries,
    "toth_freshness": _evaluate_toth_freshness,
    "toth_references": _evaluate_toth_references,
    "toth_index": _evaluate_toth_index,
    "handoff_log_required": _evaluate_handoff_log,
}


def evaluate_rule(root: Path, rule: RuleDefinition, mode: str) -> tuple[bool | None, str]:
    evaluator = _RULE_EVALUATORS.get(rule.kind)
    if evaluator is None:
        return None, f"no automated checker for rule kind {rule.kind!r}"
    return evaluator(root, rule, mode)
