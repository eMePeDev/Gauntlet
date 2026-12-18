from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from gauntlet import toth
from gauntlet.cli import app
from gauntlet.flows import TothError, run_toth_index

runner = CliRunner()

README = f"# Toth\n\nIntro text.\n\n{toth.INDEX_START}\n{toth.INDEX_END}\n\nOutro text.\n"


def _flow(root: Path, module: str, flow: str, *, covers=("src/app/*.py",), tests=(), body="", front=None) -> Path:
    path = root / "toth" / module / f"{flow}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    if front is None:
        front = (
            f"---\nmodule: {module}\nflow: {flow}\ncovers: {json.dumps(list(covers))}\n"
            f"verified_at: abc123\ntests: {json.dumps(list(tests))}\n---\n"
        )
    path.write_text(f"{front}# Flow: {flow.replace('-', ' ').title()}\n\n{body}", encoding="utf-8")
    return path


def _project(root: Path) -> Path:
    (root / "src" / "app").mkdir(parents=True)
    (root / "src" / "app" / "sync.py").write_text("def push_issue():\n    pass\n\nclass Client:\n    def send(self): ...\n")
    (root / "tests").mkdir()
    (root / "tests" / "test_sync.py").write_text("")
    (root / "toth").mkdir()
    (root / "toth" / "README.md").write_text(README, encoding="utf-8")
    return root


# --- parse_front_matter ------------------------------------------------------


def test_front_matter_parsed() -> None:
    data, error = toth.parse_front_matter("---\nmodule: cli\ncovers: [a]\n---\nbody")
    assert error is None
    assert data == {"module": "cli", "covers": ["a"]}


def test_no_front_matter_is_not_an_error() -> None:
    assert toth.parse_front_matter("# Title\n") == ({}, None)


def test_broken_front_matter_reports_its_error() -> None:
    _, error = toth.parse_front_matter("---\nmodule: [unclosed\n---\n")
    assert error and error.startswith("front matter is not valid YAML")
    _, error = toth.parse_front_matter("---\nmodule: cli\n")
    assert error == "front matter is not closed by a '---' line"
    _, error = toth.parse_front_matter("---\n- a\n- b\n---\n")
    assert error == "front matter is not a YAML mapping"


# --- load_flows --------------------------------------------------------------


def test_load_flows_skips_readmes_and_reads_fields(tmp_path: Path) -> None:
    _project(tmp_path)
    _flow(tmp_path, "cli", "issue-sync", tests=["tests/test_sync.py"])
    (tmp_path / "toth" / "cli" / "README.md").write_text("# cli\n")

    flows = toth.load_flows(tmp_path)

    assert [f.path for f in flows] == ["toth/cli/issue-sync.md"]
    flow = flows[0]
    assert (flow.module, flow.flow, flow.title) == ("cli", "issue-sync", "Issue Sync")
    assert flow.covers == ["src/app/*.py"]
    assert flow.tests == ["tests/test_sync.py"]
    assert flow.verified_at == "abc123"
    assert flow.error is None


def test_load_flows_without_toth_folder(tmp_path: Path) -> None:
    assert toth.load_flows(tmp_path) == []


def test_load_flows_reports_bad_documents(tmp_path: Path) -> None:
    _project(tmp_path)
    _flow(tmp_path, "cli", "none", front="")
    _flow(tmp_path, "cli", "moved", front="---\nmodule: issues\nflow: moved\n---\n")
    _flow(tmp_path, "cli", "typed", front="---\nmodule: cli\nflow: typed\ncovers: src/app/*.py\n---\n")

    errors = {f.flow: f.error for f in toth.load_flows(tmp_path)}

    assert errors["none"].startswith("no front matter")
    assert "'module' is 'issues'" in errors["moved"]
    assert errors["typed"] == "'covers' must be a list of strings"


# --- flows_covering ----------------------------------------------------------


def test_flows_covering_matches_with_fnmatch(tmp_path: Path) -> None:
    _project(tmp_path)
    _flow(tmp_path, "cli", "issue-sync", covers=["src/*.py"])
    _flow(tmp_path, "cli", "other", covers=["docs/*"])

    result = toth.flows_covering(toth.load_flows(tmp_path), ["src/app/sync.py", "README.md"])

    assert [(f.flow, m) for f, m in result] == [("issue-sync", ["src/app/sync.py"])]


# --- index -------------------------------------------------------------------


def test_render_index_sorted_and_linked(tmp_path: Path) -> None:
    _project(tmp_path)
    _flow(tmp_path, "issues", "render")
    _flow(tmp_path, "cli", "zeta")
    _flow(tmp_path, "cli", "alpha")
    (tmp_path / "toth" / "cli" / "README.md").write_text("# cli\n")
    (tmp_path / "toth" / "empty").mkdir()

    assert toth.render_index(tmp_path) == (
        "- [cli](cli/README.md)\n"
        "  - [Alpha](cli/alpha.md)\n"
        "  - [Zeta](cli/zeta.md)\n"
        "- empty\n"
        "- issues\n"
        "  - [Render](issues/render.md)"
    )


def test_render_index_empty(tmp_path: Path) -> None:
    _project(tmp_path)
    assert toth.render_index(tmp_path) == "_No flows mapped yet._"


def test_replace_index_block_keeps_outside_text() -> None:
    updated = toth.replace_index_block(README, "- cli")
    assert updated == f"# Toth\n\nIntro text.\n\n{toth.INDEX_START}\n- cli\n{toth.INDEX_END}\n\nOutro text.\n"
    assert toth.replace_index_block(updated, "- cli") == updated


def test_replace_index_block_needs_one_pair() -> None:
    assert toth.replace_index_block("# Toth\n", "x") is None
    assert toth.replace_index_block(f"{toth.INDEX_END}\n{toth.INDEX_START}\n", "x") is None
    assert toth.replace_index_block(f"{toth.INDEX_START}\n{toth.INDEX_START}\n{toth.INDEX_END}\n", "x") is None
    assert toth.replace_index_block(f"text {toth.INDEX_START}\n{toth.INDEX_END}\n", "x") is None


# --- reference_problems ------------------------------------------------------


def _problems(root: Path, **kwargs) -> list[str]:
    _flow(root, "cli", "issue-sync", **kwargs)
    return toth.reference_problems(root, toth.load_flows(root)[0])


def test_references_resolve(tmp_path: Path) -> None:
    _project(tmp_path)
    body = "1. `src/app/sync.py::push_issue`\n2. `src/app/sync.py::Client.send`\n3. `std::vec` is not a file.\n"
    assert _problems(tmp_path, body=body, tests=["tests/test_sync.py"]) == []


def test_reference_to_missing_file(tmp_path: Path) -> None:
    _project(tmp_path)
    assert _problems(tmp_path, body="`src/app/gone.py::push_issue`") == [
        "toth/cli/issue-sync.md: `src/app/gone.py::push_issue`: src/app/gone.py does not exist"
    ]


def test_reference_to_missing_symbol_uses_last_part(tmp_path: Path) -> None:
    _project(tmp_path)
    assert _problems(tmp_path, body="`src/app/sync.py::Client.receive` and `src/app/sync.py::push`") == [
        "toth/cli/issue-sync.md: `src/app/sync.py::Client.receive`: 'receive' is not found in src/app/sync.py",
        "toth/cli/issue-sync.md: `src/app/sync.py::push`: 'push' is not found in src/app/sync.py",
    ]


def test_covers_and_tests_that_match_nothing(tmp_path: Path) -> None:
    _project(tmp_path)
    assert _problems(tmp_path, covers=["src/app/*.py", "lib/*.rs"], tests=["tests/test_gone.py"]) == [
        "toth/cli/issue-sync.md: covers 'lib/*.rs' matches no file",
        "toth/cli/issue-sync.md: test 'tests/test_gone.py' does not exist",
    ]


def test_unreadable_document_is_one_problem(tmp_path: Path) -> None:
    _project(tmp_path)
    assert _problems(tmp_path, front="---\nmodule: [x\n---\n")[0].startswith(
        "toth/cli/issue-sync.md: front matter is not valid YAML"
    )


# --- gauntlet toth find / index ----------------------------------------------


def test_cli_find_prints_covering_flow(tmp_path: Path) -> None:
    _project(tmp_path)
    _flow(tmp_path, "cli", "issue-sync")

    result = runner.invoke(app, ["toth", "find", "src/app/sync.py", "--path", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "toth/cli/issue-sync.md — Issue Sync — covers src/app/sync.py"


def test_cli_find_accepts_absolute_paths_and_json(tmp_path: Path) -> None:
    _project(tmp_path)
    _flow(tmp_path, "cli", "issue-sync")

    result = runner.invoke(
        app, ["toth", "find", str(tmp_path / "src" / "app" / "sync.py"), "--json", "--path", str(tmp_path)]
    )

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == [
        {"path": "toth/cli/issue-sync.md", "title": "Issue Sync", "matched": ["src/app/sync.py"]}
    ]


def test_cli_find_no_match_exits_zero(tmp_path: Path) -> None:
    _project(tmp_path)
    _flow(tmp_path, "cli", "broken", front="")

    result = runner.invoke(app, ["toth", "find", "README.md", "--path", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "no mapped flow covers README.md"
    assert "warning: toth/cli/broken.md skipped: no front matter" in result.output


def test_cli_find_without_toth_exits_one(tmp_path: Path) -> None:
    result = runner.invoke(app, ["toth", "find", "x.py", "--path", str(tmp_path)])
    assert result.exit_code == 1
    assert "no toth/ folder" in result.output


def test_cli_index_rewrites_block(tmp_path: Path) -> None:
    _project(tmp_path)
    _flow(tmp_path, "cli", "issue-sync")

    first = runner.invoke(app, ["toth", "index", "--path", str(tmp_path)])
    second = runner.invoke(app, ["toth", "index", "--path", str(tmp_path)])

    assert first.exit_code == 0 and first.stdout.strip() == "Updated toth/README.md"
    assert second.exit_code == 0 and second.stdout.strip() == "toth/README.md index is up to date"
    text = (tmp_path / "toth" / "README.md").read_text()
    assert "  - [Issue Sync](cli/issue-sync.md)\n" in text
    assert text.startswith("# Toth\n\nIntro text.") and text.endswith("Outro text.\n")


def test_cli_index_without_markers_exits_one(tmp_path: Path) -> None:
    _project(tmp_path)
    (tmp_path / "toth" / "README.md").write_text("# Toth\n")

    result = runner.invoke(app, ["toth", "index", "--path", str(tmp_path)])

    assert result.exit_code == 1
    assert "needs exactly one" in result.output


def test_index_without_readme_raises(tmp_path: Path) -> None:
    (tmp_path / "toth").mkdir()
    try:
        run_toth_index(tmp_path)
    except TothError as exc:
        assert "toth/README.md does not exist" in str(exc)
    else:
        raise AssertionError("expected TothError")
