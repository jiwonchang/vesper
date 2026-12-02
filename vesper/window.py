"""The windows in which Vesper may work (docs/design.md, section 4). Times are the
computer's own local time, as its owner wrote them."""

import os
from datetime import datetime, timedelta
from pathlib import Path

from vesper.settings import ProjectEntry, Settings, Window
from vesper.when import DAYS


def closes(window: Window, now: datetime) -> datetime | None:
    """When the window closes, if it is open at `now` (local time, no zone); else None.
    A window whose end is not after its start runs past midnight, and belongs to the day
    it starts on."""
    if not window.on:
        return None
    for back in (0, 1):
        day = now.date() - timedelta(days=back)
        if DAYS[day.weekday()] not in window.days:
            continue
        start = datetime.combine(day, window.start)
        end = datetime.combine(day, window.end)
        if end <= start:
            end += timedelta(days=1)
        if start <= now < end:
            return end
    return None


def entry_for(project: Path, settings: Settings) -> ProjectEntry | None:
    """The project's entry among the maintainer's own settings, if it has one."""
    def same(path: Path) -> str:
        return os.path.normcase(str(path.expanduser().resolve()))
    for entry in settings.projects:
        if same(Path(entry.path)) == same(project):
            return entry
    return None


def said(window: Window) -> str:
    days = "every day" if set(window.days) == set(DAYS) else ", ".join(window.days)
    hours = f"{window.start:%H:%M} to {window.end:%H:%M}"
    return f"`{window.name}` ({days}, {hours}{'' if window.on else ', switched off'})"
