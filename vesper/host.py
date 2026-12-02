"""The code host: where a project's issues are. Vesper reaches it through the host's own
command-line tool, under the sign-in already on the maintainer's computer, and keeps no
account or token of its own (docs/design.md, section 7, "Whose name its work carries").

One host is built: GitHub, through `gh`. Another would give the same three things.
"""

import json
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from vesper import VesperError, when

# More ready issues than this in one project are not all seen; the run says so.
MOST_ISSUES = 500


@dataclass(frozen=True)
class Comment:
    body: str
    at: datetime
    # Written by the account Vesper acts under. Only such a comment can be one of Vesper's
    # own: anybody may type its fixed first line into a comment on a public repository.
    by_this_account: bool


@dataclass(frozen=True)
class Issue:
    number: int
    title: str
    body: str
    labels: frozenset[str]
    opened: datetime
    comments: tuple[Comment, ...] = ()


@dataclass(frozen=True)
class Repository:
    name: str
    main_branch: str


class GitHub:
    def __init__(self, folder: Path, run=subprocess.run):
        self.folder = folder
        self._run = run

    def _gh(self, *arguments: str):
        try:
            done = self._run(["gh", *arguments], cwd=self.folder, capture_output=True,
                             text=True, encoding="utf-8", errors="replace")
        except FileNotFoundError:
            raise VesperError(
                "The `gh` command was not found. Vesper reaches GitHub through it, under your "
                "own sign-in: install it (https://cli.github.com) and run `gh auth login`.") from None
        if done.returncode != 0:
            said = (done.stderr or done.stdout or "").strip()
            raise VesperError(f"`gh {' '.join(arguments[:2])}` failed in {self.folder}: {said}")
        try:
            return json.loads(done.stdout)
        except json.JSONDecodeError:
            raise VesperError(f"`gh {' '.join(arguments[:2])}` did not answer in the form expected.") from None

    def repository(self) -> Repository:
        found = self._gh("repo", "view", "--json", "nameWithOwner,defaultBranchRef")
        return Repository(found["nameWithOwner"], (found.get("defaultBranchRef") or {}).get("name") or "main")

    def open_issues(self, label: str) -> list[Issue]:
        """Every open issue that carries the label, with its comments, oldest comment first."""
        found = self._gh("issue", "list", "--state", "open", "--label", label,
                         "--limit", str(MOST_ISSUES),
                         "--json", "number,title,body,labels,createdAt,comments")
        issues = []
        for item in found:
            comments = sorted(
                (Comment(comment.get("body") or "", when.from_host(comment["createdAt"]),
                         bool(comment.get("viewerDidAuthor")))
                 for comment in item.get("comments") or []),
                key=lambda comment: comment.at)
            issues.append(Issue(
                number=item["number"],
                title=item.get("title") or "",
                body=item.get("body") or "",
                labels=frozenset(label["name"] for label in item.get("labels") or []),
                opened=when.from_host(item["createdAt"]),
                comments=tuple(comments)))
        return issues
