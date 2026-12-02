"""One issue, from the claim to the handoff (docs/design.md, section 2, steps 3 and 4, and
section 3).

So far every issue a worker has been at ends as handed on: the runner's own verification, the
review and finishing are not built, and work that has not been verified is not done.
"""

import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path

from vesper import VesperError, harness, issues, places, public, task, when, window
from vesper.contract import Contract
from vesper.git import Git
from vesper.harness import BROKE, OUT_OF_TIME, Order, Outcome
from vesper.host import Issue, Repository
from vesper.settings import ANY, Settings


@dataclass(frozen=True)
class Result:
    """What became of one issue in one run: kept in the run's record, and the report's source."""
    issue: int
    ended: str                       # "handed on", or "stopped" when Vesper itself could not go on
    branch: str
    pull_request: int | None
    state: str                       # what the worker said of its own work
    worker: str                      # how the worker ended
    seconds: float
    spent: float | None
    led_by: str
    commits: int
    lines: int
    files: int
    left_uncommitted: int
    refused: tuple[str, ...]
    reports: int = 0                 # how many of the worker's reports were posted as it worked


# A report is posted once it has been still this long, so that one half-written is not.
SETTLED_AFTER = 3.0      # seconds
LONGEST_POST = 60000     # characters: a code host has a limit for one comment


class Reports:
    """The worker's reports as it works: each new file in its notes folder is posted on the
    issue once, in the order of their names, after the check on what is made public."""

    def __init__(self, folder: Path, issue: int, run: str, most: int, host, clock, say):
        self.folder, self.issue, self.run, self.most = folder, issue, run, most
        self.host, self.clock, self.say = host, clock, say
        self.seen: set[str] = set()
        self.posted = self.kept_back = 0

    def look(self, last: bool = False) -> None:
        for file in sorted(self.folder.glob("*.md")):
            if file.name in self.seen or file.name == task.DESCRIPTION:
                continue
            try:
                if not last and time.time() - file.stat().st_mtime < SETTLED_AFTER:
                    continue
                said = file.read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                continue
            self.seen.add(file.name)
            if not said:
                continue
            if self.posted >= self.most:
                self.kept_back += 1
                continue
            try:
                self.host.comment(self.issue, task.note_text(self.clock(), self.run,
                                                             public.fit_to_post(said[:LONGEST_POST])))
                self.posted += 1
                self.say(f"  #{self.issue}: a report from the worker is posted ({file.name}).")
            except VesperError as error:
                # A report that could not be posted is no reason to stop the work.
                self.kept_back += 1
                self.say(f"  #{self.issue}: a report could not be posted ({file.name}): {error}")


def owed(issue: Issue, contract: Contract) -> str:
    """The verification still to be run for this issue, as exact commands."""
    wanted = [each for each in contract.verify.values()
              if not each.exclusive or contract.labels.get("live-check") in issue.labels]
    if not wanted:
        return "none (the project names no way to verify this)"
    return "; ".join(f"`{each.run}`" for each in wanted)


def one(issue: Issue, project: Path, repository: Repository, contract: Contract, settings: Settings,
        run: str, record: Path, host, git: Git, clock, say, adapter=None, state: Path | None = None) -> Result:
    """Claims the issue, has a worker at it, and hands it on. `clock` gives the time now."""
    branch = issues.branch(issue)
    folder = places.worktree_folder(state or places.state_folder(), repository.name, issue.number)
    record = record / str(issue.number)
    record.mkdir(parents=True, exist_ok=True)
    claimed = contract.labels["claimed"]

    host.add_label(issue.number, claimed)
    host.comment(issue.number, task.claim_text(clock(), run, branch))
    say(f"  #{issue.number}: claimed (the label `{claimed}` and a comment).")

    notes_folder = record / "notes"
    notes_folder.mkdir(exist_ok=True)
    reports = Reports(notes_folder, issue.number, run, settings.limits.notes_per_issue, host, clock, say)
    outcome = Outcome(BROKE, "", 0.0)
    notes: list[str] = []
    pull_request = None
    commits = lines = files = 0
    left: list[str] = []
    ended = "handed on"
    try:
        how = git.worktree(folder, branch, repository.main_branch)
        say(f"  #{issue.number}: a worktree on `{branch}` ({how}).")

        longest = timedelta(minutes=settings.limits.minutes_per_issue)
        must_finish_by = clock() + longest
        entry = window.entry_for(project, settings)
        any_command = entry is not None and entry.commands == ANY
        told = task.text(issue, contract, run, branch, must_finish_by, notes_folder, any_command)
        (record / "task.md").write_text(told, encoding="utf-8")
        order = Order(
            task=told, folder=folder, engine=settings.lead, longest=longest,
            reads=contract.reads, never=contract.never,
            may_run=tuple(each.run for each in contract.verify.values()), notes=notes_folder,
            any_command=any_command,
            env={"VESPER_UNATTENDED": "1", "VESPER_MUST_FINISH_BY": must_finish_by.isoformat(timespec="seconds")})
        say(f"  #{issue.number}: a worker is started ({settings.lead.said()}); it is stopped at "
            f"{when.stamp(must_finish_by)} at the latest. It may run "
            + ("any command: the maintainer's settings say so for this project." if any_command
               else "only the commands a list allows."))
        outcome = (adapter or harness.adapter(settings.lead.harness, record)).start(order, look_in=reports.look)
        reports.look(last=True)
        (record / "harness-output.txt").write_text(outcome.raw or outcome.said, encoding="utf-8")
        say(f"  #{issue.number}: the worker {outcome.how} after {when.say_length(timedelta(seconds=int(outcome.seconds)))}.")

        commits = git.commits(folder, repository.main_branch)
        left = git.uncommitted(folder)
        if commits:
            lines, files = git.size(folder, repository.main_branch)
            git.push(folder, branch)
            description = notes_folder / task.DESCRIPTION
            written = description.read_text(encoding="utf-8", errors="replace") if description.is_file() else ""
            draft = task.draft_text(issue, run, public.fit_to_post(written) if written.strip() else None)
            pull_request = host.pull_request(branch)
            if pull_request is None:
                pull_request = host.open_draft(branch, repository.main_branch, f"Vesper: {issue.title}", draft)
            elif written.strip():
                host.describe(pull_request, draft)
            say(f"  #{issue.number}: {commits} commit{'' if commits == 1 else 's'} pushed; "
                f"pull request #{pull_request} (draft).")
    except VesperError as error:
        ended = "stopped"
        (record / "stopped.txt").write_text(str(error), encoding="utf-8")
        notes.append("Vesper itself could not go on: " + public.fit_to_post(str(error)))
        say(f"  #{issue.number}: Vesper could not go on: {error}")

    answer = task.read_answer(outcome.final)
    if outcome.how == OUT_OF_TIME:
        notes.append("The worker was stopped when its time was up, and left no account of its own.")
    elif outcome.how == BROKE and ended != "stopped":
        notes.append("The worker did not end properly: " + public.fit_to_post(outcome.said or "it gave no reason"))
    elif not answer.kept_the_form and ended != "stopped":
        notes.append("The worker did not end with the lines asked of it; what it did say is in the run's record.")
    if answer.kept_the_form:
        notes.append(f"The worker says of its own work: {answer.state}. Nothing here has been verified by Vesper yet.")
    if reports.kept_back:
        notes.append(f"{reports.kept_back} more report{'' if reports.kept_back == 1 else 's'} from the worker "
                     "were not posted, and are in the run's record.")
    if not commits and ended != "stopped":
        notes.append("Nothing was committed, so there is no pull request.")
    if left:
        notes.append(f"{len(left)} changed file{' was' if len(left) == 1 else 's were'} left uncommitted, "
                     "in the worktree on the maintainer's computer.")
    for refusal in outcome.refused[:10]:
        notes.append("Refused by its permissions: " + public.fit_to_post(refusal))
    if len(outcome.refused) > 10:
        notes.append(f"... and {len(outcome.refused) - 10} more refusals, in the run's record.")
    cost = f"Cost of this run: {when.say_length(timedelta(seconds=int(outcome.seconds)))}"
    if outcome.spent is not None:
        cost += f", {outcome.spent:.2f} as the harness reports it"
    notes.append(f"{cost}; led by {settings.lead.said()}.")

    posted = task.Answer(answer.state, *(public.fit_to_post(part) for part in
                                         (answer.tried, answer.found, answer.ruled_out, answer.next_step)),
                         answer.kept_the_form)
    host.comment(issue.number, task.handoff_text(clock(), run, branch, pull_request, posted,
                                                 owed(issue, contract), notes))
    host.remove_label(issue.number, claimed)        # a handoff lets go of the claim
    say(f"  #{issue.number}: handed on (a comment; the label `{claimed}` taken off).")

    # A worktree with nothing left in it is cleared away; the branch on the host holds the work.
    if (folder / ".git").exists() and not left and (not commits or git.all_pushed(folder, branch)):
        try:
            git.remove_worktree(folder)
        except VesperError as error:
            say(f"  #{issue.number}: the worktree could not be cleared away: {error}")
    elif (folder / ".git").exists():
        say(f"  #{issue.number}: the worktree is kept, since work is left in it: {folder}")

    result = Result(issue.number, ended, branch, pull_request, answer.state, outcome.how, outcome.seconds,
                    outcome.spent, settings.lead.said(), commits, lines, files, len(left), outcome.refused,
                    reports.posted)
    (record / "result.json").write_text(json.dumps(asdict(result), indent=1), encoding="utf-8")
    (record / "answer.md").write_text(outcome.final, encoding="utf-8")
    return result

