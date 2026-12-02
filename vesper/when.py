"""Lengths of time and times of day, as the settings files write them."""

import re
from datetime import datetime, time, timedelta, timezone

_UNITS = {"s": "seconds", "m": "minutes", "h": "hours", "d": "days"}
_LENGTH = re.compile(r"(\d+)\s*([smhd])")
_CLOCK = re.compile(r"(\d{1,2}):(\d{2})")

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def length(text: str) -> timedelta:
    """'5m', '24h', '90s', '2d'. Raises ValueError for anything else."""
    found = _LENGTH.fullmatch(text.strip())
    if not found:
        raise ValueError('a length of time such as "5m", "24h" or "90s"')
    return timedelta(**{_UNITS[found[2]]: int(found[1])})


def clock(text: str) -> time:
    """'02:00', '17:30'. Raises ValueError for anything else."""
    found = _CLOCK.fullmatch(text.strip())
    if not found or int(found[1]) > 23 or int(found[2]) > 59:
        raise ValueError('a time of day such as "02:00" or "17:30"')
    return time(int(found[1]), int(found[2]))


def say_length(span: timedelta) -> str:
    """'5m', '1d', '32m 10s': the largest units that say it exactly, two at most."""
    seconds = int(span.total_seconds())
    parts = []
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60), ("s", 1)):
        if seconds >= size:
            parts.append(f"{seconds // size}{unit}")
            seconds %= size
    return " ".join(parts[:2]) or "0s"


def from_host(text: str) -> datetime:
    """A time as a code host gives it (ISO 8601, usually ending in Z), with its zone."""
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def stamp(moment: datetime) -> str:
    """A time as Vesper writes it on an issue: UTC, to the minute."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def run_id(moment: datetime) -> str:
    """The name of a run: the moment it started, in UTC, to the second."""
    return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
