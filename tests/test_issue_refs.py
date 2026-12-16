from __future__ import annotations

import json
from pathlib import Path

import pytest

from gauntlet.config import GauntletConfig
from gauntlet.github import GithubConfigError, IssueRef, parse_ref
from gauntlet.state import FeatureState, ProjectState

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("acme/shop#42", IssueRef("acme/shop", 42)),
        ("eMePeDev/Gauntlet#1", IssueRef("eMePeDev/Gauntlet", 1)),
        ("#7", IssueRef("me/default", 7)),
        ("7", IssueRef("me/default", 7)),
        (" acme/my.repo_x-1#3 ", IssueRef("acme/my.repo_x-1", 3)),
    ],
)
def test_parse_ref_forms(text: str, expected: IssueRef) -> None:
    assert parse_ref(text, "me/default") == expected


def test_short_ref_needs_the_default() -> None:
    with pytest.raises(GithubConfigError, match=r"\[github\] repo"):
        parse_ref("#7", None)


def test_malformed_default_names_the_key() -> None:
    with pytest.raises(GithubConfigError, match=r"\[github\] repo must be"):
        parse_ref("7", "not a repo")


@pytest.mark.parametrize("text", ["acme#1", "acme/shop#x", "acme/shop", "a/b/c#1", "https://github.com/a/b/issues/1"])
def test_bad_refs_are_rejected(text: str) -> None:
    with pytest.raises(GithubConfigError):
        parse_ref(text, "me/default")


def test_github_config_round_trips(tmp_path: Path) -> None:
    config = GauntletConfig(github_issues=True, github_repo="acme/shop")
    config.save(tmp_path)

    assert GauntletConfig.load(tmp_path) == config
    assert "[github]" in (tmp_path / "themis.toml").read_text(encoding="utf-8")


def test_github_defaults_off_and_unwritten(tmp_path: Path) -> None:
    GauntletConfig().save(tmp_path)

    loaded = GauntletConfig.load(tmp_path)
    assert loaded.github_issues is False
    assert loaded.github_repo is None
    assert "github" not in (tmp_path / "themis.toml").read_text(encoding="utf-8")


def test_issue_link_round_trips_and_is_found(tmp_path: Path) -> None:
    state = ProjectState(root=tmp_path)
    state.features["shop"] = FeatureState("shop", phase="specify", issue=IssueRef("acme/shop", 4))
    state.features["blog"] = FeatureState("blog", phase="specify")
    state.save()

    loaded = ProjectState.load(tmp_path)
    data = json.loads((tmp_path / "core/state.json").read_text(encoding="utf-8"))
    assert loaded.features["shop"].issue == IssueRef("acme/shop", 4)
    assert data["features"]["shop"]["issue"] == {"repo": "acme/shop", "number": 4}
    assert "issue" not in data["features"]["blog"]
    assert loaded.feature_for_issue(IssueRef("acme/shop", 4)) == "shop"
    assert loaded.feature_for_issue(IssueRef("other/shop", 4)) is None


def test_this_repos_state_file_loads_and_saves_without_diff(tmp_path: Path) -> None:
    original = (REPO_ROOT / "core/state.json").read_bytes()
    (tmp_path / "core").mkdir()
    (tmp_path / "core/state.json").write_bytes(original)

    ProjectState.load(tmp_path).save()

    assert (tmp_path / "core/state.json").read_bytes() == original
