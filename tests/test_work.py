"""The claim, the work and the handoff, with real git in folders made for the test, a made-up
host that remembers what was written to it, and a made-up worker. Nothing leaves the computer."""

import os
import subprocess
import tempfile
import time
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

from vesper import VesperError, issues, run, task
from vesper.harness import BROKE, ENDED, OUT_OF_TIME, Adapter, Outcome
from vesper.host import Comment, Repository
from tests.helpers import BODY, CONTRACT, NOW, issue

ANSWER = """I changed the total.

State: finished
Tried: changed `total.py`; ran `make total`, which printed 41.
Found: the count started at one.
Ruled out: the input file, which is right.
Next step: none
"""

IDENTITY = {"GIT_AUTHOR_NAME": "A Tester", "GIT_AUTHOR_EMAIL": "tester@example.com",
            "GIT_COMMITTER_NAME": "A Tester", "GIT_COMMITTER_EMAIL": "tester@example.com"}


def git(folder, *arguments):
    done = subprocess.run(["git", *arguments], cwd=folder, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


class WritingHost:
    """A host that remembers what it was asked to write."""

    def __init__(self, found, never_label=("agent-ok",)):
        self.issues = list(found)
        self.never_label = never_label
        self.written = []           # in order: ("label +", 4, "taken"), ("comment", 4, text), ...
        self.pull_requests = {}
        self.fail_draft = False

    def repository(self):
        return Repository("someone/something", "main")

    def open_issues(self, label):
        return [each for each in self.issues if label in each.labels]

    def add_label(self, number, label):
        assert label not in self.never_label
        self.written.append(("label +", number, label))

    def remove_label(self, number, label):
        assert label not in self.never_label
        self.written.append(("label -", number, label))

    def comment(self, number, body):
        self.written.append(("comment", number, body))

    def pull_request(self, branch):
        return self.pull_requests.get(branch)

    def open_draft(self, branch, main_branch, title, body):
        if self.fail_draft:
            raise VesperError("the host refused the pull request")
        self.written.append(("draft", branch, title, body))
        self.pull_requests[branch] = 70 + len(self.pull_requests)
        return self.pull_requests[branch]

    def describe(self, pull_request, body):
        self.written.append(("described", pull_request, body))

    def comments(self, number):
        return [entry[2] for entry in self.written if entry[0] == "comment" and entry[1] == number]


class Worker(Adapter):
    """A worker that does as the test says and no more."""
    name = "made-up"

    def __init__(self, final=ANSWER, commit=True, leave=False, how=ENDED, refused=(), reports=(), description=None):
        self.final, self.commit, self.leave, self.how, self.refused = final, commit, leave, how, refused
        self.reports, self.description = reports, description
        self.orders = []

    def start(self, order, look_in=None, run=None):
        self.orders.append(order)
        for name, said in self.reports:
            (order.notes / name).write_text(said, encoding="utf-8")
            old = time.time() - 60
            os.utime(order.notes / name, (old, old))
            look_in()
        if self.description:
            (order.notes / task.DESCRIPTION).write_text(self.description, encoding="utf-8")
        if self.commit:
            (order.folder / "total.py").write_text(f"total = 41  # {len(self.orders)}\n", encoding="utf-8")
            git(order.folder, "add", "total.py")
            git(order.folder, "commit", "-q", "-m", "The total counts from nought")
        if self.leave:
            (order.folder / "notes.txt").write_text("not committed", encoding="utf-8")
        return Outcome(self.how, self.final if self.how == ENDED else "", 75.0, spent=1.5, turns=9,
                       refused=tuple(self.refused), said="it fell over" if self.how == BROKE else "")


class WithProject(unittest.TestCase):
    """A project with a host of its own on disk, and somewhere for Vesper to keep its things."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        patched = mock.patch.dict(os.environ, IDENTITY)
        patched.start()
        self.addCleanup(patched.stop)
        self.origin = self.folder / "origin.git"
        git(self.folder, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.project = self.folder / "project"
        git(self.folder, "clone", "-q", str(self.origin), str(self.project))
        (self.project / "vesper.toml").write_text(CONTRACT, encoding="utf-8")
        (self.project / "total.py").write_text("total = 42\n", encoding="utf-8")
        git(self.project, "checkout", "-q", "-b", "main")
        git(self.project, "add", ".")
        git(self.project, "commit", "-q", "-m", "A beginning")
        git(self.project, "push", "-q", "-u", "origin", "main")
        self.state = self.folder / "state"
        self.env = {"APPDATA": str(self.folder / "none"), "XDG_CONFIG_HOME": str(self.folder / "none")}
        self.said = []
        self.ticks = 0

    def clock(self):
        self.ticks += 1
        return NOW + timedelta(minutes=self.ticks)

    def once(self, host, worker, only=None):
        return run.once(self.project, self.clock, self.env, host, self.said.append, only=only,
                        adapter=worker, state=self.state)

    def on_origin(self, branch):
        return git(self.project, "ls-remote", "--heads", str(self.origin), branch) != ""


class Work(WithProject):
    def test_claims_works_pushes_and_hands_on(self):
        host, worker = WritingHost([issue(4, title="Fix the total")]), Worker(refused=["Bash: make deploy"])
        [result] = self.once(host, worker)
        branch = "vesper/4-fix-the-total"
        kinds = [(entry[0], entry[2] if entry[0].startswith("label") else None) for entry in host.written]
        self.assertEqual(kinds, [("label +", "taken"), ("comment", None), ("draft", None),
                                 ("comment", None), ("label -", "taken")])
        claim, handoff = host.comments(4)
        self.assertEqual(issues.note(Comment(claim, NOW, True)).kind, "claimed")
        self.assertIn(f"Branch `{branch}`.", claim)
        read_back = issues.note(Comment(handoff, NOW, True))
        self.assertEqual((read_back.kind, read_back.owed), ("handed on", "make test"))
        self.assertIn(f"Branch `{branch}`, pull request #70 (draft).", handoff)
        self.assertIn("Tried: changed `total.py`; ran `make total`, which printed 41.", handoff)
        self.assertIn("Next step: none", handoff)
        self.assertIn("The worker says of its own work: finished. Nothing here has been verified by Vesper yet.", handoff)
        self.assertIn("Refused by its permissions: Bash: make deploy", handoff)
        self.assertIn("Cost of this run: 1m 15s, 1.50 as the harness reports it; led by claude-code, opus.", handoff)
        draft = [entry for entry in host.written if entry[0] == "draft"][0]
        self.assertEqual(draft[1:3], (branch, "Vesper: Fix the total"))
        self.assertIn("does not close it", draft[3])
        self.assertTrue(self.on_origin(branch))
        self.assertEqual((result.ended, result.state, result.commits, result.files, result.pull_request),
                         ("handed on", task.FINISHED, 1, 1, 70))
        # The maintainer's own folder is as it was, and the worktree is cleared away.
        self.assertEqual(git(self.project, "status", "--porcelain"), "")
        self.assertEqual(git(self.project, "rev-parse", "--abbrev-ref", "HEAD"), "main")
        self.assertFalse((self.state / "worktrees" / "someone--something" / "4").exists())

    def test_what_the_worker_is_given(self):
        host, worker = WritingHost([issue(4)]), Worker()
        self.once(host, worker)
        [order] = worker.orders
        self.assertEqual(order.folder, self.state / "worktrees" / "someone--something" / "4")
        self.assertEqual(order.engine.said(), "claude-code, opus")
        self.assertEqual(order.longest, timedelta(minutes=90))
        self.assertEqual(order.may_run, ("make test", "make live"))
        self.assertEqual(order.env["VESPER_UNATTENDED"], "1")
        self.assertIn("2030-03-06T04:3", order.env["VESPER_MUST_FINISH_BY"])
        self.assertIn("#4: Issue 4", order.task)

    def test_the_record_of_a_run_is_kept_on_the_computer(self):
        self.once(WritingHost([issue(4)]), Worker())
        [record] = list((self.state / "runs").iterdir())
        self.assertIn("#4: handed on", (record / "run.log").read_text(encoding="utf-8"))
        for name in ("task.md", "answer.md", "result.json", "harness-output.txt"):
            self.assertTrue((record / "4" / name).is_file(), name)
        self.assertTrue((record / "results.json").is_file())

    def test_nothing_committed_means_no_pull_request(self):
        host = WritingHost([issue(4)])
        [result] = self.once(host, Worker(commit=False))
        self.assertIsNone(result.pull_request)
        self.assertIn("no pull request.", host.comments(4)[1])
        self.assertIn("Nothing was committed, so there is no pull request.", host.comments(4)[1])
        self.assertFalse(self.on_origin("vesper/4-issue-4"))

    def test_work_left_uncommitted_keeps_the_worktree_and_says_so(self):
        host = WritingHost([issue(4)])
        [result] = self.once(host, Worker(leave=True))
        self.assertEqual(result.left_uncommitted, 1)
        self.assertIn("1 changed file was left uncommitted, in the worktree", host.comments(4)[1])
        self.assertTrue((self.state / "worktrees" / "someone--something" / "4" / "notes.txt").is_file())

    def test_a_worker_stopped_at_its_time(self):
        host = WritingHost([issue(4)])
        [result] = self.once(host, Worker(how=OUT_OF_TIME))
        handoff = host.comments(4)[1]
        self.assertIn("The worker was stopped when its time was up", handoff)
        self.assertIn("Tried: (the worker did not say)", handoff)
        self.assertEqual((result.worker, result.state, result.pull_request), (OUT_OF_TIME, task.UNFINISHED, 70))
        self.assertIn(("label -", 4, "taken"), host.written)

    def test_a_worker_that_fell_over_or_did_not_keep_the_form(self):
        host = WritingHost([issue(4), issue(5)])
        self.once(host, Worker(how=BROKE), only=4)
        self.assertIn("The worker did not end properly: it fell over", host.comments(4)[1])
        self.once(host, Worker(final="All done, I think."), only=5)
        self.assertIn("The worker did not end with the lines asked of it", host.comments(5)[1])
        self.assertNotIn("says of its own work", host.comments(5)[1])

    def test_what_looks_private_is_not_posted(self):
        private = ANSWER.replace("the count started at one", "see /home/someone/notes for the cause")  # made up, to test the check itself. private-check: allow
        host = WritingHost([issue(4)])
        self.once(host, Worker(final=private, refused=["Read: C:\\Users\\someone\\secret.txt"]))  # made up, to test the check itself. private-check: allow
        handoff = host.comments(4)[1]
        self.assertNotIn("someone", handoff)
        self.assertIn("Found: (withheld: it seems to hold a person's home folder in a path.", handoff)
        self.assertIn("Tried: changed `total.py`", handoff)
        [record] = list((self.state / "runs").iterdir())
        self.assertIn("/home/someone/notes", (record / "4" / "answer.md").read_text(encoding="utf-8"))  # made up, to test the check itself. private-check: allow

    def test_the_next_run_continues_the_branch_and_its_pull_request(self):
        host, worker = WritingHost([issue(4)]), Worker()
        self.once(host, worker)
        [second] = self.once(host, worker)
        self.assertEqual((second.commits, second.pull_request), (2, 70))
        self.assertEqual(len([entry for entry in host.written if entry[0] == "draft"]), 1)
        self.assertEqual(git(self.project, "rev-list", "--count", "origin/main..origin/vesper/4-issue-4"), "2")

    def test_when_vesper_itself_cannot_go_on_the_issue_is_still_let_go(self):
        host = WritingHost([issue(4)])
        host.fail_draft = True
        [result] = self.once(host, Worker())
        self.assertEqual(result.ended, "stopped")
        self.assertIn("Vesper itself could not go on: the host refused the pull request", host.comments(4)[1])
        self.assertEqual(host.written[-1], ("label -", 4, "taken"))

    def test_kept_to_one_issue(self):
        host = WritingHost([issue(4), issue(5), issue(6, labels=("agent-ok", "needs-person"))])
        results = self.once(host, Worker(), only=5)
        self.assertEqual([result.issue for result in results], [5])
        self.assertEqual(host.comments(4), [])
        self.assertEqual(self.once(host, Worker(), only=6), [])
        self.assertIn("#6 is not taken, because it carries `needs-person`", "\n".join(self.said))
        with self.assertRaisesRegex(VesperError, "#9 is not an open issue that carries `agent-ok`"):
            self.once(host, Worker(), only=9)

    def test_an_issue_that_lacks_parts_is_told_and_not_worked(self):
        host, worker = WritingHost([issue(4, body="Please fix.")]), Worker()
        self.assertEqual(self.once(host, worker), [])
        [told] = host.comments(4)
        self.assertEqual(issues.note(Comment(told, NOW, True)).kind, "not taken")
        self.assertEqual(worker.orders, [])
        self.assertEqual([entry[0] for entry in host.written], ["comment"])

    def test_no_more_than_the_limit(self):
        host = WritingHost([issue(4), issue(5), issue(6)])
        self.assertEqual([result.issue for result in self.once(host, Worker())], [6, 5])
