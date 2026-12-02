"""The project's side of the contract: its vesper.toml (docs/project-contract.md, part 1)."""

import os
import re
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from vesper import VesperError
from vesper.reading import Problems, Table, read_toml
from vesper.settings import PERSONAL

NUMBER = 1
FILE = "vesper.toml"

# Vesper's word for each label. A project gives its own label for each of the first four;
# the last two only if it has such a thing.
LABELS_NEEDED = ("ready", "claimed", "prepared", "hands-off")
LABELS_IF_USED = ("live-check", "critical")

_NOT_A_PROJECTS = "is not for a project to set: it belongs in the maintainer's own settings"
_VARIABLE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


@dataclass(frozen=True)
class Verification:
    name: str
    run: str
    longest: timedelta
    exclusive: bool = False


@dataclass(frozen=True)
class Done:
    """A kind of work Vesper may finish without the maintainer, and on what terms."""
    kind: str
    needs: tuple[str, ...] = ()
    largest_change: int | None = None
    never_touching: tuple[str, ...] = ()


@dataclass(frozen=True)
class Contract:
    file: str
    rules: tuple[str, ...]
    guide: tuple[str, ...]
    reads: tuple[str, ...]
    never: tuple[str, ...]
    labels: dict[str, str]
    verify: dict[str, Verification]
    done: tuple[Done, ...]
    prepared: tuple[str, ...]
    changelog: str | None
    # Of the settings a project may set, the ones this project did (laid over the others).
    gives: dict = field(default_factory=dict)


def load(project: Path, env: dict | None = None) -> Contract:
    env = os.environ if env is None else env
    path = project / FILE
    if not path.is_file():
        for old in ("vesper.yml", "vesper.yaml"):
            if (project / old).is_file():
                raise VesperError(
                    f"{project / old}: the contract is written in TOML and named {FILE}. "
                    "This file is in the earlier YAML form, which nothing ever read: write it "
                    "again as docs/project-contract.md, part 1, shows.")
        raise VesperError(
            f"{path}: there is no such file. A project tells Vesper how it is to be treated "
            "in this file: see docs/project-contract.md.")

    problems = Problems(str(path))
    top = Table(read_toml(path), problems)

    number = top.whole("contract", required=True)
    if number is not None and number != NUMBER:
        problems.add("contract", f"this Vesper reads contract {NUMBER}, and the file says {number}")

    def paths(key: str) -> tuple[str, ...]:
        found = []
        for entry in top.texts(key) or ():
            for name in _VARIABLE.findall(entry):
                if not env.get(name):
                    problems.add(key, f"the environment variable {name} is not set")
            found.append(_VARIABLE.sub(lambda match: env.get(match[1], match[0]), entry))
        return tuple(found)

    rules = top.texts("rules") or ()
    guide = top.texts("guide") or ()
    reads = paths("reads")
    never = paths("never")

    labels_table = top.table("labels", required=True)
    labels = {}
    for word in LABELS_NEEDED + LABELS_IF_USED:
        label = labels_table.text(word, required=word in LABELS_NEEDED)
        if label:
            labels[word] = label
    labels_table.close()
    for label in sorted({label for label in labels.values() if list(labels.values()).count(label) > 1}):
        problems.add("labels", f"the label {label!r} is given for more than one thing")

    verify = {}
    for name, table in top.each("verify").items():
        run = table.text("run", required=True)
        longest = table.span("longest", required=True)
        exclusive = table.yes_no("exclusive")
        table.close()
        if run and longest:
            verify[name] = Verification(name, run, longest, bool(exclusive))

    finish = top.table("finish")
    trial = finish.yes_no("trial")
    done = []
    for table in finish.tables("done"):
        kind = table.text("kind", required=True)
        needs = table.texts("needs") or ()
        for name in needs:
            if name not in verify:
                problems.add(table.at("needs"), f"names the verification {name!r}, and there is none under verify")
        largest = table.whole("largest-change", least=1)
        never_touching = table.texts("never-touching") or ()
        table.close()
        if kind:
            done.append(Done(kind, needs, largest, never_touching))
    prepared = []
    for table in finish.tables("prepared"):
        kind = table.text("kind", required=True)
        table.close()
        if kind:
            prepared.append(kind)
    finish.close()

    limits_table = top.table("limits")
    limits = {
        "issues-per-run": limits_table.whole("issues-per-run", least=1),
        "runs-before-handing-back": limits_table.whole("runs-before-handing-back", least=1),
        "new-issues-per-run": limits_table.whole("new-issues-per-run"),
    }
    limits_table.close({key: _NOT_A_PROJECTS for key in
                        ("stop-new-work-before-end", "claim-lapses-after", "minutes-per-issue")})

    changelog = top.text("changelog")
    top.close({**PERSONAL, **{key: _NOT_A_PROJECTS for key in
                              ("settings", "tiers", "roles", "helpers", "report", "safety")}})
    problems.raise_if_any()

    gives = {"limits": {key: value for key, value in limits.items() if value is not None}}
    if trial is not None:
        gives["finish"] = {"trial": trial}
    return Contract(str(path), rules, guide, reads, never, labels, verify,
                    tuple(done), tuple(prepared), changelog, gives)
