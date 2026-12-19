"""A fake `gh` for issue-sync tests: no network, ever.

Used two ways:
- as a script (``python fake_gh.py <gh args>``), installed as ``gh`` at the
  front of ``PATH`` by `FakeGitHub.install`; it serves the subcommands
  `gauntlet.github.GhClient` uses from a JSON store, keyed per repository,
  and appends every invocation to a log;
- as a test helper (`FakeGitHub`) to seed issues and read the store and log.

Like GitHub it drops a body's trailing newline. Like FR3 demands, it
refuses any call that does not name its target: an ``issue``/``label``
command without ``--repo``, or a ``gh api`` path that is not an explicit
``repos/<owner>/<name>/…``.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

STORE_ENV = "FAKE_GH_STORE"
LOG_ENV = "FAKE_GH_LOG"
FAIL_ENV = "FAKE_GH_FAIL"

_API_PATH = re.compile(r"^repos/(?P<repo>[A-Za-z0-9-]+/[A-Za-z0-9._-]+)/issues/(?P<rest>.+)$")
READ_PREFIXES = (("issue", "view"), ("label", "list"))
COMMENT_JQ = ".[] | {id, body}"  # must equal gauntlet.github._COMMENT_JQ


# --------------------------------------------------------------------------- #
# script side                                                                  #
# --------------------------------------------------------------------------- #


def _die(message: str, code: int = 1) -> int:
    sys.stderr.write(message + "\n")
    return code


def _opt(args: list[str], name: str) -> str | None:
    if name in args:
        return args[args.index(name) + 1]
    return None


def _strip(body: str) -> str:
    return body.rstrip("\n")  # GitHub drops the trailing newline it is given


def _repo_store(store: dict, repo: str) -> dict:
    return store["repos"].setdefault(repo, {"issues": {}, "labels": [], "comments": {}})


def _issue_or_die(repo_store: dict, number: str):
    return repo_store["issues"].get(number)


def main(argv: list[str]) -> int:
    with open(os.environ[LOG_ENV], "a", encoding="utf-8") as log:
        log.write(json.dumps(argv) + "\n")
    if os.environ.get(FAIL_ENV):
        return _die("HTTP 502: fake gh told to fail")

    store_path = Path(os.environ[STORE_ENV])
    store = json.loads(store_path.read_text(encoding="utf-8"))
    stdin = sys.stdin.read() if "-" in argv else ""

    if argv[:1] in (["issue"], ["label"]):
        repo = _opt(argv, "--repo")
        if not repo:
            return _die(f"fake gh: refusing untargeted call (no --repo): {argv}", 2)
        rs = _repo_store(store, repo)
        sub = argv[1]
        if argv[0] == "label":
            if sub == "list":
                print(json.dumps([{"name": n} for n in rs["labels"]]))
                return 0
            if sub == "create":
                if argv[2] not in rs["labels"]:
                    rs["labels"].append(argv[2])
            else:
                return _die(f"fake gh: unsupported {argv}")
        elif sub == "create":
            number = str(max((int(n) for n in rs["issues"]), default=0) + 1)
            rs["issues"][number] = {
                "number": int(number), "title": _opt(argv, "--title"), "state": "OPEN",
                "body": _strip(stdin), "labels": [],
            }
            store_path.write_text(json.dumps(store), encoding="utf-8")
            print(f"https://github.com/{repo}/issues/{number}")
            return 0
        else:
            number = argv[2]
            issue = _issue_or_die(rs, number)
            if issue is None:
                return _die(f"GraphQL: Could not resolve to an issue or pull request with the number of {number}.")
            if sub == "view":
                fields = _opt(argv, "--json").split(",")
                out = {k: issue[k] for k in fields if k != "labels"}
                if "labels" in fields:
                    out["labels"] = [{"name": n} for n in issue["labels"]]
                print(json.dumps(out))
                return 0
            if sub == "edit":
                if "--body-file" in argv:
                    issue["body"] = _strip(stdin)
                for name in filter(None, (_opt(argv, "--add-label") or "").split(",")):
                    if name not in rs["labels"]:
                        return _die(f"could not add label: '{name}' not found")
                    if name not in issue["labels"]:
                        issue["labels"].append(name)
                for name in filter(None, (_opt(argv, "--remove-label") or "").split(",")):
                    if name in issue["labels"]:
                        issue["labels"].remove(name)
            elif sub == "close":
                issue["state"] = "CLOSED"
            elif sub == "reopen":
                issue["state"] = "OPEN"
            elif sub == "comment":
                store["next_comment_id"] += 1
                rs["comments"].setdefault(number, []).append(
                    {"id": store["next_comment_id"], "body": _strip(stdin)}
                )
            else:
                return _die(f"fake gh: unsupported {argv}")
        store_path.write_text(json.dumps(store), encoding="utf-8")
        return 0

    if argv[:1] == ["api"]:
        paths = [a for a in argv[1:] if not a.startswith("-") and a not in ("PATCH", "GET", "POST")]
        match = _API_PATH.match(paths[0]) if paths else None
        if match is None or "{" in argv[1]:
            return _die(f"fake gh: refusing untargeted api path: {argv}", 2)
        rs = _repo_store(store, match["repo"])
        rest = match["rest"]
        method = _opt(argv, "-X") or "GET"
        comments_of = re.match(r"^(\d+)/comments$", rest)
        if method == "GET" and comments_of:
            # Only the call GhClient makes: --paginate with its exact --jq, which
            # the real gh applies per page and prints one object per line.
            if "--paginate" not in argv or _opt(argv, "--jq") != COMMENT_JQ:
                return _die(f"fake gh: unsupported comments read {argv}")
            if comments_of[1] in rs.get("corrupt_comments", []):
                print("[{not json")
                return 0
            for comment in rs["comments"].get(comments_of[1], []):
                print(json.dumps({"id": comment["id"], "body": comment["body"]}))
            return 0
        one = re.match(r"^comments/(\d+)$", rest)
        if method == "PATCH" and one:
            for comments in rs["comments"].values():
                for comment in comments:
                    if comment["id"] == int(one[1]):
                        comment["body"] = _strip(json.loads(stdin)["body"])
                        store_path.write_text(json.dumps(store), encoding="utf-8")
                        print(json.dumps(comment))
                        return 0
            return _die("HTTP 404: Not Found")
        return _die(f"fake gh: unsupported {argv}")

    return _die(f"fake gh: unsupported {argv}")


# --------------------------------------------------------------------------- #
# test side                                                                    #
# --------------------------------------------------------------------------- #


class FakeGitHub:
    def __init__(self, directory: Path) -> None:
        self.dir = directory
        self.bin = directory / "fake-bin"
        self.store_path = directory / "gh-store.json"
        self.log_path = directory / "gh-calls.log"
        self.bin.mkdir(parents=True, exist_ok=True)
        self.store_path.write_text(json.dumps({"repos": {}, "next_comment_id": 1000}), encoding="utf-8")
        self.log_path.write_text("", encoding="utf-8")

    def install(self, monkeypatch) -> "FakeGitHub":
        script = Path(__file__).resolve()
        gh = self.bin / "gh"
        gh.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        gh.chmod(0o755)
        if os.name == "nt":
            (self.bin / "gh.cmd").write_text(f'@"{sys.executable}" "{script}" %*\n', encoding="utf-8")
        # Only the fake and system tools: the real `gh` must never be reachable.
        monkeypatch.setenv("PATH", os.pathsep.join([str(self.bin), "/usr/bin", "/bin"]))
        monkeypatch.setenv(STORE_ENV, str(self.store_path))
        monkeypatch.setenv(LOG_ENV, str(self.log_path))
        monkeypatch.delenv(FAIL_ENV, raising=False)
        return self

    def remove(self) -> None:
        """Make `gh` absent."""
        for name in ("gh", "gh.cmd"):
            (self.bin / name).unlink(missing_ok=True)

    def fail(self, monkeypatch) -> None:
        monkeypatch.setenv(FAIL_ENV, "1")

    # --- store -----------------------------------------------------------------

    def _load(self) -> dict:
        return json.loads(self.store_path.read_text(encoding="utf-8"))

    def _save(self, store: dict) -> None:
        self.store_path.write_text(json.dumps(store), encoding="utf-8")

    def add_issue(self, repo: str, number: int, title: str = "An issue", body: str = "",
                  labels: list[str] | None = None, state: str = "OPEN") -> None:
        store = self._load()
        rs = _repo_store(store, repo)
        for name in labels or []:
            if name not in rs["labels"]:
                rs["labels"].append(name)
        rs["issues"][str(number)] = {
            "number": number, "title": title, "state": state, "body": _strip(body),
            "labels": list(labels or []),
        }
        self._save(store)

    def add_comment(self, repo: str, number: int, body: str) -> int:
        store = self._load()
        store["next_comment_id"] += 1
        _repo_store(store, repo)["comments"].setdefault(str(number), []).append(
            {"id": store["next_comment_id"], "body": body}
        )
        self._save(store)
        return store["next_comment_id"]

    def corrupt_comments(self, repo: str, number: int) -> None:
        """Make reads of this issue's comments print a line that is not JSON."""
        store = self._load()
        _repo_store(store, repo).setdefault("corrupt_comments", []).append(str(number))
        self._save(store)

    def issue(self, repo: str, number: int) -> dict:
        return self._load()["repos"][repo]["issues"][str(number)]

    def issues(self, repo: str) -> dict:
        return self._load()["repos"].get(repo, {}).get("issues", {})

    def comments(self, repo: str, number: int) -> list[dict]:
        return self._load()["repos"][repo]["comments"].get(str(number), [])

    def labels(self, repo: str) -> list[str]:
        return self._load()["repos"][repo]["labels"]

    # --- log -------------------------------------------------------------------

    def calls(self) -> list[list[str]]:
        return [json.loads(line) for line in self.log_path.read_text(encoding="utf-8").splitlines()]

    def write_calls(self) -> list[list[str]]:
        def is_read(call: list[str]) -> bool:
            if tuple(call[:2]) in READ_PREFIXES:
                return True
            return call[:1] == ["api"] and "-X" not in call
        return [call for call in self.calls() if not is_read(call)]

    def clear_log(self) -> None:
        self.log_path.write_text("", encoding="utf-8")


def repo_of(call: list[str]) -> str | None:
    """The repository a logged call targeted."""
    if "--repo" in call:
        return call[call.index("--repo") + 1]
    for arg in call:
        match = _API_PATH.match(arg)
        if match:
            return match["repo"]
    return None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
