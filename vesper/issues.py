"""What Vesper reads in an issue and writes on one: the parts an issue must have before it is
taken (docs/project-contract.md, part 5) and the comments with a fixed first line (part 4).

All of it is a check of form, done by code. Nothing here judges what an issue means.
"""

import re
from dataclasses import dataclass
from datetime import datetime

from vesper import when
from vesper.host import Comment, Issue


@dataclass(frozen=True)
class Part:
    name: str
    begins: tuple[str, ...]      # what a heading for it starts with, once reduced to plain words
    may_be_unknown: bool


PARTS = (
    Part("What is wrong, or wanted", ("what is wrong", "what is wanted"), False),
    Part("How to see it", ("how to see",), False),
    Part("What is known", ("what is known",), True),
    Part("Where to begin", ("where to begin",), True),
    Part("Suggested approach", ("suggested approach",), True),
    Part("Done when", ("done when",), False),
    Part("Limits", ("limits",), False),
    Part("Context", ("context",), False),
)

# What counts as no answer. "_No response_" is what a code host's issue form leaves in a
# part that was left empty.
_NO_ANSWER = ("", "no response", "not known", "unknown")

_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$")
_FENCE = re.compile(r"^ {0,3}(```|~~~)")
_REMARK = re.compile(r"<!--.*?-->", re.DOTALL)


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split())


def sections(body: str) -> list[tuple[str, str]]:
    """Each heading of the body, reduced to plain words, with the text under it. The text
    runs to the next heading of the same or a higher level. A heading inside a block of code
    is not one."""
    lines = body.splitlines()
    headings = []
    fenced = False
    for at, line in enumerate(lines):
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and (found := _HEADING.match(line)):
            headings.append((at, len(found[1]), _plain(found[2])))
    result = []
    for place, (at, level, title) in enumerate(headings):
        end = next((later for later, its_level, _ in headings[place + 1:] if its_level <= level), len(lines))
        result.append((title, "\n".join(lines[at + 1:end])))
    return result


def missing(body: str) -> list[str]:
    """The parts the issue lacks, in the contract's order. Empty when it may be taken."""
    found = sections(body)
    lacking = []
    for part in PARTS:
        texts = [text for title, text in found
                 if any(title == start or title.startswith(start + " ") for start in part.begins)]
        if not texts:
            lacking.append(f"{part.name} (no such heading)")
        elif not part.may_be_unknown and all(_plain(_REMARK.sub("", text)) in _NO_ANSWER for text in texts):
            lacking.append(f"{part.name} (not answered)")
    return lacking


# --- Vesper's own comments -----------------------------------------------------------------

STANDINGS = ("claimed", "handed on", "done", "prepared", "handed back")
_FIRST_LINE = re.compile(r"^\*\*Vesper: (claimed|handed on|done|prepared|handed back|not taken|found)\*\*(.*)$")
_RUN = re.compile(r"\brun ([0-9A-Za-z_-]+)")
_OWED = re.compile(r"^Verification owed:[ \t]*(.*)$", re.MULTILINE)
_MISSING = re.compile(r"Missing:[ \t]*(.*?)\.?[ \t]*$")


@dataclass(frozen=True)
class Note:
    """One of Vesper's comments, as far as the runner needs to read it."""
    kind: str
    at: datetime
    run: str
    owed: str | None = None       # the verification a handoff says is owed
    missing: str | None = None    # the parts a "not taken" says are missing


def note(comment: Comment) -> Note | None:
    if not comment.by_this_account:
        return None
    lines = comment.body.strip().splitlines()
    found = _FIRST_LINE.match(lines[0].strip()) if lines else None
    if not found:
        return None
    run = _RUN.search(found[2])
    owed = _OWED.search(comment.body) if found[1] == "handed on" else None
    owed = owed[1].strip().strip("`").strip() if owed else None
    lacking = _MISSING.search(found[2]) if found[1] == "not taken" else None
    return Note(found[1], comment.at, run[1] if run else "unknown",
                owed if owed and _plain(owed) != "none" else None,
                lacking[1].strip() if lacking else None)


def notes(issue: Issue) -> list[Note]:
    return [found for comment in issue.comments if (found := note(comment))]


def branch(issue: Issue) -> str:
    """vesper/<issue number>-<a few words of its title>."""
    words = _plain(issue.title.encode("ascii", "ignore").decode()).split()[:5]
    slug = "-".join(words)[:40].rstrip("-")
    return f"vesper/{issue.number}-{slug}" if slug else f"vesper/{issue.number}"


def claim_text(now: datetime, run: str, branch_name: str) -> str:
    return f"**Vesper: claimed** at {when.stamp(now)}, run {run}. Branch `{branch_name}`."


def said_missing(lacking: list[str]) -> str:
    return "; ".join(lacking)


def not_taken_text(now: datetime, run: str, lacking: list[str]) -> str:
    return f"**Vesper: not taken** at {when.stamp(now)}, run {run}. Missing: {said_missing(lacking)}."
