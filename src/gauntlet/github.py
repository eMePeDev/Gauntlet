"""GitHub access for issue sync, through the user's `gh` CLI. See docs/ENGINE.md.

Every call names its target explicitly — ``--repo <owner>/<name>`` on
``gh issue``/``gh label`` and ``repos/<owner>/<name>/…`` paths on ``gh api``.
With several git remotes ``gh`` silently prefers one named ``upstream`` when
it has to guess, so nothing here ever lets it guess, and there is
deliberately no code path that derives a repository from git remotes.
Authentication is ``gh``'s own: no token is read, stored or asked for.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

REPO_PATTERN = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")
_FULL_REF = re.compile(r"^(?P<repo>[^#\s]+)#(?P<number>\d+)$")
_SHORT_REF = re.compile(r"^#?(?P<number>\d+)$")

REPO_KEY = "[github] repo"


class GithubConfigError(ValueError):
    """A repository or issue reference that cannot be used as a target."""


class GhError(RuntimeError):
    """`gh` is missing, a `gh` call failed, or its output could not be read."""


# Applied by `gh` to each page of a paginated read, so the output is one
# compact JSON object per line whether this `gh` merges pages into one array
# or prints them back to back (`[...][...]`, as older releases did).
_COMMENT_JQ = ".[] | {id, body}"


def _parse_comment_lines(out: str, command: str) -> list[dict]:
    """Parse `gh api … --jq _COMMENT_JQ` output; fail closed on any bad line."""
    comments: list[dict] = []
    for line in out.splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            item = None
        if (
            not isinstance(item, dict)
            or type(item.get("id")) is not int
            or not isinstance(item.get("body"), str)
        ):
            raise GhError(f"`{command}` printed an unreadable comment line: {line[:80]!r}")
        comments.append({"id": item["id"], "body": item["body"]})
    return comments


@dataclass(frozen=True)
class IssueRef:
    repo: str
    number: int

    def __str__(self) -> str:
        return f"{self.repo}#{self.number}"

    def to_dict(self) -> dict:
        return {"repo": self.repo, "number": self.number}

    @classmethod
    def from_dict(cls, data: dict) -> "IssueRef":
        return cls(repo=data["repo"], number=int(data["number"]))


def validate_repo(repo: str, source: str) -> str:
    """`repo` if it is a well-formed `<owner>/<name>`; else an error naming `source`."""
    if not isinstance(repo, str) or not REPO_PATTERN.match(repo):
        raise GithubConfigError(f"{source} must be '<owner>/<name>', got {repo!r}.")
    return repo


def default_repo(configured: str | None) -> str | None:
    """The validated `[github] repo` default, or None when it is not set."""
    return None if configured is None else validate_repo(configured, REPO_KEY)


def parse_ref(text: str, configured_default: str | None) -> IssueRef:
    """Resolve `<owner>/<name>#<n>`, or `#<n>` / `<n>` against `[github] repo`."""
    text = text.strip()
    full = _FULL_REF.match(text)
    if full:
        return IssueRef(validate_repo(full["repo"], f"Issue reference {text!r}"), int(full["number"]))
    short = _SHORT_REF.match(text)
    if short:
        repo = default_repo(configured_default)
        if repo is None:
            raise GithubConfigError(
                f"Issue reference {text!r} names no repository and {REPO_KEY} is not set "
                "in themis.toml — use '<owner>/<name>#<n>'."
            )
        return IssueRef(repo, int(short["number"]))
    raise GithubConfigError(f"Not an issue reference: {text!r} — use '<owner>/<name>#<n>', '#<n>' or '<n>'.")


PHASE_LABEL_PREFIX = "phase:"
PHASE_LABEL_COLOR = "5319E7"
PHASE_LABEL_DESCRIPTIONS = {
    "specify": "Gauntlet: spec written, not yet refined",
    "refined": "Gauntlet: spec refined",
    "planned": "Gauntlet: spec approved, plan being written",
    "tasks": "Gauntlet: plan approved, tasks being written",
    "implement": "Gauntlet: tasks approved, implementation in progress",
    "done": "Gauntlet: all tasks done and verdict passed",
}


class GhClient:
    """Thin wrapper over `gh`; one instance caches label lists per repository."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._labels: dict[str, set[str]] = {}

    def run(self, args: list[str], stdin: str | None = None) -> str:
        try:
            result = subprocess.run(
                ["gh", *args], cwd=self.root, input=stdin, capture_output=True, text=True
            )
        except FileNotFoundError:
            raise GhError("the `gh` CLI is not installed (https://cli.github.com)") from None
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip() or f"exit {result.returncode}"
            raise GhError(f"`gh {' '.join(args[:2])}` failed: {detail}")
        return result.stdout

    # --- reads ---------------------------------------------------------------

    def view_issue(self, ref: IssueRef) -> dict:
        out = self.run(
            ["issue", "view", str(ref.number), "--repo", ref.repo,
             "--json", "number,title,state,body,labels"]
        )
        data = json.loads(out)
        data["labels"] = [label["name"] for label in data.get("labels", [])]
        return data

    def issue_comments(self, ref: IssueRef) -> list[dict]:
        out = self.run(
            ["api", f"repos/{ref.repo}/issues/{ref.number}/comments", "--paginate", "--jq", _COMMENT_JQ]
        )
        return _parse_comment_lines(out, "gh api issues/comments")

    # --- writes --------------------------------------------------------------

    def create_issue(self, repo: str, title: str, body: str) -> IssueRef:
        out = self.run(["issue", "create", "--repo", repo, "--title", title, "--body-file", "-"], stdin=body)
        match = re.search(r"/issues/(\d+)\s*$", out.strip())
        if not match:
            raise GhError(f"`gh issue create` printed no issue URL: {out.strip()!r}")
        return IssueRef(repo, int(match[1]))

    def edit_body(self, ref: IssueRef, body: str) -> None:
        self.run(["issue", "edit", str(ref.number), "--repo", ref.repo, "--body-file", "-"], stdin=body)

    def set_labels(self, ref: IssueRef, add: list[str], remove: list[str]) -> None:
        args = ["issue", "edit", str(ref.number), "--repo", ref.repo]
        if add:
            args += ["--add-label", ",".join(add)]
        if remove:
            args += ["--remove-label", ",".join(remove)]
        self.run(args)

    def ensure_labels(self, repo: str, names: list[str]) -> None:
        if repo not in self._labels:
            out = self.run(["label", "list", "--repo", repo, "--json", "name", "--limit", "1000"])
            self._labels[repo] = {label["name"] for label in json.loads(out or "[]")}
        for name in names:
            if name in self._labels[repo]:
                continue
            phase = name.removeprefix(PHASE_LABEL_PREFIX)
            self.run(
                ["label", "create", name, "--repo", repo,
                 "--color", PHASE_LABEL_COLOR,
                 "--description", PHASE_LABEL_DESCRIPTIONS.get(phase, "Gauntlet phase")]
            )
            self._labels[repo].add(name)

    def create_comment(self, ref: IssueRef, body: str) -> None:
        self.run(["issue", "comment", str(ref.number), "--repo", ref.repo, "--body-file", "-"], stdin=body)

    def edit_comment(self, repo: str, comment_id: int, body: str) -> None:
        self.run(
            ["api", "-X", "PATCH", f"repos/{repo}/issues/comments/{comment_id}", "--input", "-"],
            stdin=json.dumps({"body": body}),
        )

    def close(self, ref: IssueRef) -> None:
        self.run(["issue", "close", str(ref.number), "--repo", ref.repo, "--reason", "completed"])

    def reopen(self, ref: IssueRef) -> None:
        self.run(["issue", "reopen", str(ref.number), "--repo", ref.repo])
