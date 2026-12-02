"""Vesper's settings: three files, each laid over the one before (docs/design.md, section 6).

  1. vesper/config/defaults.toml   as it comes; nothing about any person, computer or project
  2. the maintainer's own          on their computer only, never shared
  3. the project's vesper.toml     for the few settings a project may set for itself
"""

import copy
import os
import sys
from dataclasses import dataclass, field
from datetime import time, timedelta
from importlib import resources
from pathlib import Path

from vesper import VesperError, when
from vesper.reading import Problems, Table, read_toml

FORM = 1

# The settings a project may give in its vesper.toml. The same keys are marked
# "[a project may set this]" in defaults.toml, and a test holds the two together.
PROJECT_MAY_SET = (
    "limits.issues-per-run",
    "limits.runs-before-handing-back",
    "limits.new-issues-per-run",
    "finish.trial",
)

# What is one person's alone, and so may be given only in that person's own file.
PERSONAL = {
    "windows": "is the maintainer's alone: when a computer is free goes in their own settings, never here",
    "projects": "is the maintainer's alone: paths on a computer go in their own settings, never here",
}


@dataclass(frozen=True)
class Engine:
    """What does a piece of work: a harness and a model, and the tier they came from."""
    harness: str | None
    model: str | None
    effort: str | None = None
    tier: str | None = None

    def said(self) -> str:
        parts = [self.harness or "no harness set", self.model or "no model set"]
        if self.effort:
            parts.append(f"effort {self.effort}")
        if self.tier:
            parts.append(f"tier {self.tier}")
        return ", ".join(parts)


@dataclass(frozen=True)
class Helper:
    name: str
    engine: Engine
    what_for: str


@dataclass(frozen=True)
class Window:
    name: str
    days: tuple[str, ...]
    start: time
    end: time
    on: bool = True


@dataclass(frozen=True)
class ProjectEntry:
    path: str
    windows: tuple[str, ...]


@dataclass(frozen=True)
class Limits:
    issues_per_run: int
    runs_before_handing_back: int
    stop_new_work_before_end: timedelta
    claim_lapses_after: timedelta
    minutes_per_issue: int
    new_issues_per_run: int


@dataclass(frozen=True)
class Settings:
    lead: Engine
    lead_goes_up_a_tier: bool
    reviewer: Engine
    helpers: tuple[Helper, ...]
    windows: tuple[Window, ...]
    projects: tuple[ProjectEntry, ...]
    limits: Limits
    trial: bool
    report_keep: str
    report_send: str
    safety: dict = field(default_factory=dict)
    # Where each layer was read from, for the account a run gives of itself.
    defaults_file: str = ""
    own_file: str | None = None
    own_looked_for: str = ""
    project_gave: tuple[str, ...] = ()


def defaults_text() -> tuple[str, str]:
    source = resources.files("vesper.config").joinpath("defaults.toml")
    return str(source), source.read_text(encoding="utf-8")


def own_path(env: dict | None = None, platform: str = sys.platform) -> Path:
    """Where the maintainer's own settings are looked for."""
    env = os.environ if env is None else env
    if env.get("VESPER_SETTINGS"):
        return Path(env["VESPER_SETTINGS"])
    if platform == "win32":
        base = Path(env["APPDATA"]) if env.get("APPDATA") else Path.home() / "AppData" / "Roaming"
    else:
        base = Path(env["XDG_CONFIG_HOME"]) if env.get("XDG_CONFIG_HOME") else Path.home() / ".config"
    return base / "vesper" / "settings.toml"


def lay_over(under: dict, over: dict) -> dict:
    """`over` laid on `under`: a table is merged key by key, anything else is replaced whole."""
    result = copy.deepcopy(under)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = lay_over(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def _engine(table: Table) -> dict:
    return {
        "tier": table.text("tier"),
        "harness": table.text("harness"),
        "model": table.text("model"),
        "effort": table.text("effort"),
    }


def _clock(table: Table, key: str, whole: bool) -> time | None:
    # TOML has a time of day of its own (02:00:00, with the seconds); both it and "02:00" will do.
    if isinstance(table.data.get(key), time):
        table.taken.add(key)
        return table.data[key]
    value = table.text(key, required=whole)
    if value is None:
        return None
    try:
        return when.clock(value)
    except ValueError as error:
        table.problems.add(table.at(key), f"must be {error}, and is {value!r}")
        return None


def _read(data: dict, problems: Problems, whole: bool, personal_allowed: bool) -> Settings | None:
    """Checks one file, or the three laid together (`whole`), and for the whole gives the
    settings. A single file gives only what it changes, so nothing in it is required."""
    top = Table(data, problems)
    form = top.whole("settings", required=whole)
    if form is not None and form != FORM:
        problems.add("settings", f"this Vesper reads form {FORM} of the settings, and the file says {form}")

    tiers = {}
    for name, table in top.each("tiers").items():
        tiers[name] = {"harness": table.text("harness"), "model": table.text("model")}
        table.close({"tier": "a tier names a harness and a model, not another tier"})

    def resolve(where: str, given: dict) -> Engine:
        tier = given.get("tier")
        base = tiers.get(tier, {}) if tier else {}
        if whole and tier and tier not in tiers:
            problems.add(f"{where}.tier", f"names the tier {tier!r}, and there is no such tier")
        harness = given.get("harness") or base.get("harness")
        model = given.get("model") or base.get("model")
        # The tier is said only where it supplies something.
        from_tier = tier if tier and not (given.get("harness") and given.get("model")) else None
        if whole and not (harness and model):
            problems.add(where, "has no harness and model: give them, or a tier that has them")
        return Engine(harness, model, given.get("effort"), from_tier)

    if whole:
        for name, given in tiers.items():
            if not (given["harness"] and given["model"]):
                problems.add(f"tiers.{name}", "needs a harness and a model")

    roles = top.table("roles", required=whole)
    lead_table = roles.table("lead", required=whole)
    lead_given = _engine(lead_table)
    goes_up = lead_table.yes_no("goes-up-a-tier")
    lead_table.close()
    reviewer_table = roles.table("reviewer", required=whole)
    reviewer_given = _engine(reviewer_table)
    reviewer_table.close()
    roles.close()

    helpers = []
    for name, table in top.each("helpers").items():
        given = _engine(table)
        what_for = table.text("for", required=whole)
        table.close()
        helpers.append(Helper(name, resolve(f"helpers.{name}", given), what_for or ""))

    windows = []
    for table in top.tables("windows"):
        name = table.text("name", required=True)
        days = table.texts("days", required=True) or ()
        for day in days:
            if day not in when.DAYS:
                problems.add(table.at("days"), f"{day!r} is not a day: use {', '.join(when.DAYS)}")
        start = _clock(table, "from", True)
        end = _clock(table, "until", True)
        on = table.yes_no("on")
        table.close()
        if name and start is not None and end is not None:
            windows.append(Window(name, days, start, end, True if on is None else on))
    names = [window.name for window in windows]
    for name in sorted({name for name in names if names.count(name) > 1}):
        problems.add("windows", f"two windows are named {name!r}")

    projects = []
    for table in top.tables("projects"):
        path = table.text("path", required=True)
        its_windows = table.texts("windows") or ()
        table.close()
        for name in its_windows:
            if whole and name not in names:
                problems.add(table.at("windows"), f"names the window {name!r}, and there is no such window")
        if path:
            projects.append(ProjectEntry(path, its_windows))

    if not personal_allowed:
        for key, why in PERSONAL.items():
            if key in data:
                problems.add(key, why)

    limits_table = top.table("limits", required=whole)
    limits = (
        limits_table.whole("issues-per-run", required=whole, least=1),
        limits_table.whole("runs-before-handing-back", required=whole, least=1),
        limits_table.span("stop-new-work-before-end", required=whole),
        limits_table.span("claim-lapses-after", required=whole),
        limits_table.whole("minutes-per-issue", required=whole, least=1),
        limits_table.whole("new-issues-per-run", required=whole),
    )
    limits_table.close()

    finish = top.table("finish", required=whole)
    trial = finish.yes_no("trial", required=whole)
    finish.close()

    report = top.table("report", required=whole)
    keep = report.text("keep", required=whole, one_of=("file",))
    send = report.text("send", required=whole, one_of=("none", "mail", "issue"))
    report.close()

    safety_table = top.table("safety", required=whole)
    safety = {
        "act-only-on-labels-from": safety_table.text("act-only-on-labels-from", required=whole),
        "network": safety_table.text("network", required=whole),
        "check-public-text": safety_table.yes_no("check-public-text", required=whole),
    }
    safety_table.close()
    top.close()

    lead = resolve("roles.lead", lead_given)
    reviewer = resolve("roles.reviewer", reviewer_given)
    if not whole or problems.found:
        return None
    return Settings(
        lead=lead,
        lead_goes_up_a_tier=bool(goes_up),
        reviewer=reviewer,
        helpers=tuple(helpers),
        windows=tuple(windows),
        projects=tuple(projects),
        limits=Limits(*limits),
        trial=trial,
        report_keep=keep,
        report_send=send,
        safety=safety,
    )


def check_layer(file: str, data: dict, personal_allowed: bool) -> None:
    problems = Problems(file)
    _read(data, problems, whole=False, personal_allowed=personal_allowed)
    problems.raise_if_any()


def load(project_gives: dict | None = None, env: dict | None = None,
         own_file: Path | None = None) -> Settings:
    """The three layers laid together. `project_gives` is what the project's vesper.toml set
    of the settings a project may set (the contract's reader has already checked it)."""
    env = os.environ if env is None else env
    defaults_file, text = defaults_text()
    laid = read_toml(Path(defaults_file), text)
    check_layer(defaults_file, laid, personal_allowed=False)

    looked_for = own_file or own_path(env)
    found = None
    if looked_for.is_file():
        own = read_toml(looked_for)
        check_layer(str(looked_for), own, personal_allowed=True)
        laid = lay_over(laid, own)
        found = str(looked_for)
    elif own_file or env.get("VESPER_SETTINGS"):
        # Asked for by name and not there: that is a mistake, not an absence.
        raise VesperError(f"{looked_for}: there is no such file (it was named as your own settings).")

    gave = []
    for dotted in PROJECT_MAY_SET:
        table, key = dotted.split(".")
        if key in (project_gives or {}).get(table, {}):
            laid = lay_over(laid, {table: {key: project_gives[table][key]}})
            gave.append(dotted)

    problems = Problems("the settings, laid together")
    settings = _read(laid, problems, whole=True, personal_allowed=True)
    problems.raise_if_any()
    return Settings(**{**settings.__dict__, "defaults_file": defaults_file, "own_file": found,
                       "own_looked_for": str(looked_for), "project_gave": tuple(gave)})
