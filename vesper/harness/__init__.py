"""Harnesses: the programs that run a model with tools (docs/design.md, section 5).

Vesper contains no harness. For each one it can start there is an adapter here, which knows
how to start that harness on a task in a folder with a model, limit what it may do, stop it
at its time, and read what it did. The rest of Vesper knows only what is in this file.
"""

import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from vesper import VesperError
from vesper.settings import Engine

ENDED, OUT_OF_TIME, BROKE = "ended", "out of time", "broke"


@dataclass(frozen=True)
class Order:
    """Everything a harness is given for one piece of work."""
    task: str                       # the whole of what the worker is told
    folder: Path                    # where it works: it may write here and nowhere else
    engine: Engine                  # the model, and the effort if one is set
    longest: timedelta              # it is stopped when this has passed
    reads: tuple[str, ...] = ()     # folders outside `folder` it may read, and only read
    never: tuple[str, ...] = ()     # paths it may not touch at all
    may_run: tuple[str, ...] = ()   # commands it may run, each with any options after it
    any_command: bool = False       # it may run any command at all: the maintainer's choice for a project
    notes: Path | None = None       # a folder outside `folder` it may also write in: its notes as it works
    env: dict = field(default_factory=dict)   # added to the environment it is started in


@dataclass(frozen=True)
class Outcome:
    """What became of it."""
    how: str                        # ENDED by itself, OUT_OF_TIME, or BROKE
    final: str                      # its last message; empty if it gave none
    seconds: float
    spent: float | None = None      # what the harness says it cost, in its own currency; None if it does not say
    turns: int | None = None
    refused: tuple[str, ...] = ()   # what it tried that its permissions refused, if the harness says
    said: str = ""                  # for BROKE: what went wrong, for the run's record
    raw: str = ""                   # the harness's own output, for the run's record only


class Adapter:
    """One harness. An adapter overrides these two."""
    name = ""

    def command(self, order: Order) -> tuple[list[str], str | None]:
        """The command line, and what is typed into it (or None)."""
        raise NotImplementedError

    def read(self, how: str, seconds: float, code: int | None, out: str, err: str) -> Outcome:
        raise NotImplementedError

    def start(self, order: Order, look_in=None, run=None) -> Outcome:
        """`look_in` is called every little while as the harness works, and once more at its end."""
        argv, typed = self.command(order)
        how, seconds, code, out, err = (run or run_until)(argv, typed, order.folder, order.longest, order.env,
                                                          look_in)
        return self.read(how, seconds, code, out, err)


LOOK_IN_EVERY = 15.0     # seconds


def run_until(argv: list[str], typed: str | None, folder: Path, longest: timedelta,
              env: dict | None = None, look_in=None) -> tuple[str, float, int | None, str, str]:
    """Runs the command to its end, or stops it and everything it started when its time is
    up. Nothing of it is left running afterwards: the maintainer may want the computer.
    While it runs, `look_in` is called every little while."""
    started = time.monotonic()
    own_group = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32"
                 else {"start_new_session": True})
    try:
        process = subprocess.Popen(argv, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                                   env={**os.environ, **(env or {})}, **own_group)
    except FileNotFoundError:
        raise VesperError(f"The `{argv[0]}` command was not found.") from None
    try:
        while True:
            left = longest.total_seconds() - (time.monotonic() - started)
            if left <= 0:
                stop_tree(process)
                out, err = process.communicate()
                return OUT_OF_TIME, time.monotonic() - started, None, out, err
            try:
                # Asking again after a wait that ran out loses nothing of what was said meanwhile.
                out, err = process.communicate(typed, timeout=min(left, LOOK_IN_EVERY))
                return ENDED, time.monotonic() - started, process.returncode, out, err
            except subprocess.TimeoutExpired:
                typed = None
                if look_in:
                    look_in()
    except BaseException:
        # Vesper itself is being stopped (a key, a signal): the worker goes with it.
        stop_tree(process)
        raise


def stop_tree(process: subprocess.Popen) -> None:
    """Stops the process and every process it started."""
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()


def adapter(name: str, record: Path | None = None) -> Adapter:
    """The adapter for the harness the settings name."""
    from vesper.harness.claude_code import ClaudeCode
    known = {ClaudeCode.name: ClaudeCode}
    if name not in known:
        raise VesperError(f"There is no adapter for the harness {name!r}. Built so far: {', '.join(sorted(known))}.")
    return known[name](settings_folder=record)
