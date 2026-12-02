"""A check on what Vesper is about to write where others can read it: a comment on an issue,
a pull request (docs/design.md, section 7, "Nothing private leaves the computer").

A worker's own words go into these, and a worker has seen the maintainer's computer. Text
that looks as if it holds something private is not posted; it stays in the run's record.
"""

import re

_ALLOWED_ADDRESS = re.compile(r"(@users\.noreply\.github\.com|^noreply@anthropic\.com|@example\.(com|org|net))$")
_ADDRESS = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_LOOKS_PRIVATE = (
    ("a person's home folder in a path",
     re.compile(r"(?i)([A-Z]:[\\/]+Users[\\/]+(?!Public\b|Default\b|<)[^\\/\s\"'`<>]+|/(Users|home)/(?!<)[A-Za-z0-9._-]+/)")),
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY")),
    ("an access token",
     re.compile(r"\b(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|gho_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9_-]{20,}"
                r"|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})")),
    ("a password, secret or key written out",
     re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|token|access[_-]?token|auth[_-]?token)\b"
                r"\s*[:=]\s*[\"'][^\"'\s]{6,}[\"']")),
)


def looks_private(text: str) -> list[str]:
    """What the text seems to hold that should not be made public. Empty when nothing was seen.
    Only the kind of thing is said, never the thing."""
    seen = []
    if any(not _ALLOWED_ADDRESS.search(found.group()) for found in _ADDRESS.finditer(text)):
        seen.append("an email address")
    seen += [what for what, pattern in _LOOKS_PRIVATE if pattern.search(text)]
    return seen


WITHHELD = "(withheld: it seems to hold {what}. It is in the run's record on the maintainer's computer.)"


def fit_to_post(text: str) -> str:
    """The text, or a line saying it was withheld and why."""
    seen = looks_private(text)
    return WITHHELD.format(what=" and ".join(seen)) if seen else text
