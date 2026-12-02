import contextlib
import io
import unittest
from datetime import datetime

from vesper import VesperError, cli, run, window
from vesper.settings import Window
from vesper.when import clock
from tests.helpers import BODY, CONTRACT, NOW, FakeHost, WithFolder, ago, claim, issue


class DryRun(WithFolder):
    def dry(self, issues_found, contract=CONTRACT, own=None, now=NOW):
        said = []
        self.host = FakeHost(issues_found)
        run.dry(self.project(contract), now, self.env, self.host, said.append,
                own_file=self.own(own) if own else None)
        return "\n".join(said)

    def test_says_what_a_run_would_do(self):
        said = self.dry([
            issue(4, title="Fix the total", labels=("agent-ok", "needs-live")),
            issue(5, labels=("agent-ok", "taken"), comments=[claim(ago(hours=1), "R0")]),
            issue(6, body="Please fix."),
            issue(7, labels=("agent-ok", "needs-person")),
            issue(8, labels=("not-ready",)),
        ])
        self.assertEqual(self.host.asked, ["agent-ok"])
        self.assertIn("a dry run on someone/something", said)
        self.assertIn("Run 20300306T030000Z.", said)
        self.assertIn("4 open issues carry `agent-ok`.", said)
        self.assertIn("#4 Fix the total\n        because by age: it was opened on 2030-03-02", said)
        self.assertIn("**Vesper: claimed** at 2030-03-06 03:00 UTC, run 20300306T030000Z. "
                      "Branch `vesper/4-fix-the-total`.", said)
        self.assertIn("on the branch `vesper/4-fix-the-total` from `main`", said)
        self.assertIn("One worker for each issue, started inside the project: claude-code, opus.", said)
        self.assertNotIn("led next time", said)
        self.assertIn("quick: `make test` (at most 5m)", said)
        self.assertIn("live: `make live` (at most 10m, one session at a time)", said)
        self.assertIn("There is no `everything`", said)
        self.assertIn("it carries `needs-live`", said)
        self.assertIn("the same harness and model as the worker", said)
        self.assertIn("prepared at most. The trial is on", said)
        self.assertIn("#5 Issue 5\n        because run R0 has claimed it", said)
        self.assertIn("would write: **Vesper: not taken** at 2030-03-06 03:00 UTC, run 20300306T030000Z. "
                      "Missing: What is wrong, or wanted (no such heading); ", said)
        self.assertIn("#7 Issue 7\n        because it carries `needs-person`", said)
        self.assertNotIn("#8", said)
        self.assertIn("GUIDE.md   <- not found in the project", said)
        self.assertNotIn("RULES.md   <-", said)

    def test_nothing_ready(self):
        said = self.dry([])
        self.assertIn("0 open issues carry `agent-ok`.", said)
        self.assertIn("Nothing would be taken.", said)

    def test_a_project_the_maintainer_has_given_no_window(self):
        self.assertIn("not among the projects in the maintainer's settings", self.dry([]))

    def test_the_window_open_and_closed(self):
        own = ('[[windows]]\nname = "night"\ndays = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]\n'
               'from = "00:00"\nuntil = "23:59"\n[[projects]]\npath = \'' + str(self.folder / "project") + "'\n"
               'windows = ["night"]\n')
        self.assertIn("is open until 23:59. Nothing new is started after 23:39.", self.dry([], own=own))
        self.assertIn("The window: closed now", self.dry([], own=own.replace("until", "on = false\nuntil")))

    def test_out_of_trial(self):
        said = self.dry([issue(1)], contract=CONTRACT.replace("trial = true", "trial = false"))
        self.assertIn("Kinds that may be finished as done here: fix", said)

    def test_a_reviewer_unlike_the_lead(self):
        said = self.dry([issue(1)], own='[roles]\nlead = { steps-up-to = "stronger" }\n'
                                        'reviewer = { harness = "other", model = "m", effort = "high" }\n')
        self.assertIn("The review: other, m, effort high.", said)
        self.assertIn("An issue it could not finish is led next time by stronger.", said)
        self.assertNotIn("the same harness", said)

    def test_something_wrong_in_the_contract_stops_it_before_the_host_is_asked(self):
        self.host = FakeHost([])
        with self.assertRaises(VesperError):
            run.dry(self.project("contract = 1\n"), NOW, self.env, self.host, lambda line: None)
        self.assertEqual(self.host.asked, [])


class Windows(unittest.TestCase):
    night = Window("night", ("mon", "tue", "wed"), clock("22:00"), clock("06:00"))
    day = Window("day", ("wed",), clock("09:00"), clock("17:00"))

    def test_open_within_its_hours_on_its_days(self):
        self.assertEqual(window.closes(self.day, datetime(2030, 3, 6, 9, 0)), datetime(2030, 3, 6, 17, 0))
        self.assertIsNone(window.closes(self.day, datetime(2030, 3, 6, 17, 0)))
        self.assertIsNone(window.closes(self.day, datetime(2030, 3, 7, 12, 0)))

    def test_a_window_past_midnight_belongs_to_the_day_it_starts(self):
        # Wednesday's window is still open early on Thursday; Thursday has none of its own.
        self.assertEqual(window.closes(self.night, datetime(2030, 3, 7, 5, 0)), datetime(2030, 3, 7, 6, 0))
        self.assertIsNone(window.closes(self.night, datetime(2030, 3, 7, 23, 0)))
        self.assertEqual(window.closes(self.night, datetime(2030, 3, 6, 23, 0)), datetime(2030, 3, 7, 6, 0))

    def test_switched_off(self):
        off = Window("day", ("wed",), clock("09:00"), clock("17:00"), on=False)
        self.assertIsNone(window.closes(off, datetime(2030, 3, 6, 12, 0)))


class Command(WithFolder):
    def call(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(arguments))
        return code, out.getvalue() + err.getvalue()

    def test_what_is_not_built_says_so(self):
        code, said = self.call("doctor")
        self.assertEqual(code, 2)
        self.assertIn("is not built yet", said)

    def test_a_run_must_be_asked_for_as_dry_or_as_real(self):
        # Neither of these may start anything: a test never begins a real run.
        for arguments in (("run",), ("run", "--dry", "--once")):
            code, said = self.call(*arguments)
            self.assertEqual(code, 2, arguments)
            self.assertIn("say which", said)

    def test_a_folder_that_is_no_project(self):
        code, said = self.call("run", "--dry", "--project", str(self.folder / "nowhere"))
        self.assertEqual(code, 1)
        self.assertIn("there is no such folder", said)
