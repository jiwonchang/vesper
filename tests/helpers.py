"""Made-up projects, issues and hosts for the tests. Nothing here is from any real project."""

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from vesper.host import Comment, Issue, Repository

NOW = datetime(2030, 3, 6, 3, 0, tzinfo=timezone.utc)      # a Wednesday

CONTRACT = """
contract = 1
rules = ["RULES.md"]
guide = ["GUIDE.md"]

[labels]
ready = "agent-ok"
hands-off = "needs-person"
live-check = "needs-live"
critical = "urgent"
claimed = "taken"
prepared = "to-look-at"

[verify.quick]
run = "make test"
longest = "5m"

[verify.live]
run = "make live"
longest = "10m"
exclusive = true

[finish]
trial = true

[[finish.done]]
kind = "fix"
needs = ["quick"]

[limits]
issues-per-run = 2
"""

BODY = """## What is wrong
The total is one too high.

## How to see it
Run `make total` and read the last line.

## What is known
_No response_

## Where to begin
`total.py`

## Suggested approach
not known

## Done when
`make total` prints 41.

## Limits
None beyond the project's rules.

## Context
The note on totals.
"""


def ago(**length) -> datetime:
    return NOW - timedelta(**length)


def issue(number, labels=("agent-ok",), body=BODY, opened=None, comments=(), title=None) -> Issue:
    return Issue(number, title or f"Issue {number}", body, frozenset(labels),
                 opened or ago(days=number), tuple(comments))


def claim(at, run="R1", by_this_account=True) -> Comment:
    return Comment(f"**Vesper: claimed** at some time, run {run}. Branch `vesper/1-x`.", at, by_this_account)


def handoff(at, run="R1", owed="none") -> Comment:
    return Comment(f"**Vesper: handed on** at some time, run {run}. Branch `vesper/1-x`, pull request #9 (draft).\n\n"
                   f"Tried: a\nFound: b\nRuled out: c\nVerification owed: {owed}\nNext step: d", at, True)


class FakeHost:
    """Answers what a run may ask. It has nothing that writes, so a dry run that tried to
    change anything would fail here."""

    def __init__(self, issues):
        self.issues = list(issues)
        self.asked = []

    def repository(self):
        return Repository("someone/something", "main")

    def open_issues(self, label):
        self.asked.append(label)
        return [each for each in self.issues if label in each.labels]


class WithFolder(unittest.TestCase):
    """A test with an empty folder of its own, and an environment that points at no real settings."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.env = {"APPDATA": str(self.folder / "none"), "XDG_CONFIG_HOME": str(self.folder / "none")}

    def project(self, contract=CONTRACT, name="vesper.toml") -> Path:
        project = self.folder / "project"
        project.mkdir(exist_ok=True)
        (project / name).write_text(contract, encoding="utf-8")
        (project / "RULES.md").write_text("rules", encoding="utf-8")
        return project

    def own(self, text) -> Path:
        path = self.folder / "own.toml"
        path.write_text(text, encoding="utf-8")
        return path
