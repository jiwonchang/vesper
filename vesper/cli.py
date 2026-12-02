"""The `vesper` command (docs/design.md, section 6). Built so far: `vesper run --dry` and `--once`."""

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from vesper import STAGE, VesperError, __version__, run

NOT_BUILT = ("init", "doctor", "on", "off", "status", "report")


def repository_root(folder: Path) -> Path:
    """The root of the repository the folder is in."""
    if not folder.is_dir():
        raise VesperError(f"{folder}: there is no such folder.")
    try:
        done = subprocess.run(["git", "-C", str(folder), "rev-parse", "--show-toplevel"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise VesperError("The `git` command was not found.") from None
    if done.returncode != 0:
        raise VesperError(f"{folder}: is not in a git repository. Run Vesper in a project, or name one with --project.")
    return Path(done.stdout.strip())


def main(arguments: list[str] | None = None) -> int:
    """0: done. 1: Vesper could not go on, and said why. 2: the command was not understood,
    or asks for something not built yet."""
    parser = argparse.ArgumentParser(
        prog="vesper",
        description="Works through a repository's backlog while its maintainer is away. "
                    f"This is {STAGE}: only `vesper run` is built.")
    parser.add_argument("--version", action="version", version=f"vesper {__version__} ({STAGE})")
    commands = parser.add_subparsers(dest="command", metavar="command")
    run_command = commands.add_parser("run", help="one run: --dry to say what it would do, --once to do it")
    run_command.add_argument("--dry", action="store_true",
                             help="go through a whole run and say what it would do, changing nothing")
    run_command.add_argument("--once", action="store_true",
                             help="one run now, in the foreground: claims issues, starts a worker on each, hands on")
    run_command.add_argument("--issue", type=int, metavar="NUMBER", help="keep the run to this one issue")
    run_command.add_argument("--project", type=Path, default=Path.cwd(), metavar="FOLDER",
                             help="the project to run on (default: the one this folder is in)")
    for name in NOT_BUILT:
        commands.add_parser(name, help="not built yet")
    given = parser.parse_args(arguments)

    for stream in (sys.stdout, sys.stderr):
        # An issue's title may hold a character the terminal cannot show; that is no reason to stop.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    if given.command is None:
        parser.print_help()
        return 2
    if given.command != "run":
        print(f"vesper: `vesper {given.command}` is not built yet. So far there is `vesper run`.", file=sys.stderr)
        return 2
    if given.dry == given.once:
        print("vesper: say which: `vesper run --dry` to see what a run would do, or `vesper run --once` "
              "to do one now. Running by a schedule is not built yet.", file=sys.stderr)
        return 2
    try:
        if given.once:
            run.once(repository_root(given.project), only=given.issue)
        else:
            run.dry(repository_root(given.project), datetime.now().astimezone())
    except VesperError as error:
        print(f"vesper: {error}", file=sys.stderr)
        return 1
    return 0
