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
    def __init__(self, folder: Path, run=subprocess.run, never_label: tuple[str, ...] = ()):
        """`never_label`: labels this host will not put on or take off anything. Vesper never
        applies or removes the label that marks an issue ready (docs/design.md, section 7), and
        that is held here, where the label would be written, and not left to each caller."""
        self.folder = folder
        self._run = run
        self.never_label = never_label

    def _gh_text(self, *arguments: str, said_in: str | None = None) -> str:
        try:
            done = self._run(["gh", *arguments], cwd=self.folder, capture_output=True, input=said_in,
                             text=True, encoding="utf-8", errors="replace")
        except FileNotFoundError:
            raise VesperError(
                "The `gh` command was not found. Vesper reaches GitHub through it, under your "
                "own sign-in: install it (https://cli.github.com) and run `gh auth login`.") from None
        if done.returncode != 0:
            said = (done.stderr or done.stdout or "").strip()
            raise VesperError(f"`gh {' '.join(arguments[:2])}` failed in {self.folder}: {said}")
        return done.stdout or ""

    def _gh(self, *arguments: str):
        try:
            return json.loads(self._gh_text(*arguments))
        except json.JSONDecodeError:
            raise VesperError(f"`gh {' '.join(arguments[:2])}` did not answer in the form expected.") from None

    # --- what changes something on the host ------------------------------------------------

    def _label(self, how: str, number: int, label: str) -> None:
        if label in self.never_label:
            raise VesperError(f"Vesper does not put the label `{label}` on an issue or take it off: "
                              "that is the maintainer's to do.")
        self._gh_text("issue", "edit", str(number), how, label)

    def add_label(self, number: int, label: str) -> None:
        self._label("--add-label", number, label)

    def remove_label(self, number: int, label: str) -> None:
        self._label("--remove-label", number, label)

    def comment(self, number: int, body: str) -> None:
        self._gh_text("issue", "comment", str(number), "--body-file", "-", said_in=body)

    def pull_request(self, branch: str) -> int | None:
        """The open pull request for the branch, if there is one."""
        found = self._gh("pr", "list", "--head", branch, "--state", "open", "--json", "number")
        return found[0]["number"] if found else None

    def open_draft(self, branch: str, main_branch: str, title: str, body: str) -> int:
        answer = self._gh_text("pr", "create", "--draft", "--head", branch, "--base", main_branch,
                               "--title", title, "--body-file", "-", said_in=body)
        last = answer.strip().rsplit("/", 1)[-1]
        if not last.isdigit():
            raise VesperError("`gh pr create` did not say which pull request it opened.")
        return int(last)

    def describe(self, pull_request: int, body: str) -> None:
        self._gh_text("pr", "edit", str(pull_request), "--body-file", "-", said_in=body)

    # --- what only reads -------------------------------------------------------------------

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
