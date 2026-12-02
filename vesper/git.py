"""What Vesper does with git in a project: a worktree and a branch of its own for each issue,
and pushing that branch (docs/design.md, section 7, "How Vesper works in a repository").

It never touches the maintainer's folder beyond adding and removing its own worktrees, never
pushes to the main branch, never rewrites history and never skips a hook. The worker commits;
the runner does not commit for it.
"""

import subprocess
from pathlib import Path

from vesper import VesperError

REMOTE = "origin"


class Git:
    def __init__(self, project: Path, run=subprocess.run):
        self.project = project
        self._run = run

    def _git(self, *arguments: str, cwd: Path | None = None, check: bool = True) -> tuple[int, str]:
        try:
            done = self._run(["git", *arguments], cwd=cwd or self.project, capture_output=True,
                             text=True, encoding="utf-8", errors="replace")
        except FileNotFoundError:
            raise VesperError("The `git` command was not found.") from None
        if check and done.returncode != 0:
            said = (done.stderr or done.stdout or "").strip()
            raise VesperError(f"`git {' '.join(arguments[:2])}` failed in {cwd or self.project}: {said}")
        return done.returncode, (done.stdout or "").strip()

    def fetch(self) -> None:
        self._git("fetch", "--quiet", REMOTE)

    def _has(self, reference: str) -> bool:
        return self._git("rev-parse", "--verify", "--quiet", reference, check=False)[0] == 0

    def worktree(self, folder: Path, branch: str, main_branch: str) -> str:
        """A worktree at `folder` on `branch`. Says how it came to be: "new" from the current
        main branch, "continued" from the branch an earlier run pushed, or "found" when the
        earlier run's worktree is still there."""
        if (folder / ".git").exists():
            on = self._git("rev-parse", "--abbrev-ref", "HEAD", cwd=folder)[1]
            if on != branch:
                raise VesperError(f"{folder}: holds the branch `{on}`, not `{branch}`. It was left by "
                                  "something else; Vesper does not touch it.")
            return "found"
        if folder.exists() and any(folder.iterdir()):
            raise VesperError(f"{folder}: is not empty and is not a worktree. Vesper does not touch it.")
        folder.parent.mkdir(parents=True, exist_ok=True)
        self.fetch()
        if self._has(f"refs/heads/{branch}"):
            self._git("worktree", "add", str(folder), branch)
            return "continued"
        if self._has(f"refs/remotes/{REMOTE}/{branch}"):
            self._git("worktree", "add", "--track", "-b", branch, str(folder), f"{REMOTE}/{branch}")
            return "continued"
        self._git("worktree", "add", "--no-track", "-b", branch, str(folder), f"{REMOTE}/{main_branch}")
        return "new"

    def commits(self, folder: Path, main_branch: str) -> int:
        """How many commits the branch has that the main branch has not."""
        return int(self._git("rev-list", "--count", f"{REMOTE}/{main_branch}..HEAD", cwd=folder)[1])

    def uncommitted(self, folder: Path) -> list[str]:
        """The changed and new files the worker left uncommitted (ignored files apart)."""
        listed = self._git("status", "--porcelain", cwd=folder)[1]
        return [line[3:] for line in listed.splitlines() if line.strip()]

    def size(self, folder: Path, main_branch: str) -> tuple[int, int]:
        """Lines changed (added and removed together) and files changed, against the main branch."""
        counted = self._git("diff", "--numstat", f"{REMOTE}/{main_branch}...HEAD", cwd=folder)[1]
        lines = files = 0
        for line in counted.splitlines():
            added, removed, _ = line.split("\t", 2)
            files += 1
            lines += (int(added) if added.isdigit() else 0) + (int(removed) if removed.isdigit() else 0)
        return lines, files

    def push(self, folder: Path, branch: str) -> None:
        self._git("push", "--quiet", "--set-upstream", REMOTE, branch, cwd=folder)

    def all_pushed(self, folder: Path, branch: str) -> bool:
        """Whether the host has every commit of the branch (false if it has no such branch)."""
        if not self._has(f"refs/remotes/{REMOTE}/{branch}"):
            return False
        return self._git("rev-list", "--count", f"{REMOTE}/{branch}..HEAD", cwd=folder)[1] == "0"

    def remove_worktree(self, folder: Path) -> None:
        """Only a worktree with nothing left in it is removed; git itself refuses otherwise."""
        self._git("worktree", "remove", str(folder))
