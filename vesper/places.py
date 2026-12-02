"""Where Vesper keeps what is its own on the maintainer's computer: the worktrees it works
in and the record of each run. Nothing here is in any repository."""

import os
import sys
from pathlib import Path


def state_folder(env: dict | None = None, platform: str = sys.platform) -> Path:
    """VESPER_STATE if it is set; else the system's place for a program's own files."""
    env = os.environ if env is None else env
    if env.get("VESPER_STATE"):
        return Path(env["VESPER_STATE"])
    if platform == "win32":
        base = Path(env["LOCALAPPDATA"]) if env.get("LOCALAPPDATA") else Path.home() / "AppData" / "Local"
    else:
        base = Path(env["XDG_STATE_HOME"]) if env.get("XDG_STATE_HOME") else Path.home() / ".local" / "state"
    return base / "vesper"


def worktree_folder(state: Path, repository: str, issue: int) -> Path:
    """One folder for each issue of each repository, so that a later run finds the earlier one's."""
    return state / "worktrees" / repository.replace("/", "--") / str(issue)


def run_folder(state: Path, run: str) -> Path:
    return state / "runs" / run
