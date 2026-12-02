"""What a worker reports as it works, and the description it writes for its pull request."""

import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

from vesper import VesperError, harness, task
from vesper.contract import Contract
from vesper.harness import ENDED, OUT_OF_TIME, Order
from vesper.harness.claude_code import permissions, rule_path
from vesper.settings import Engine
from tests.helpers import NOW, issue
from tests.test_work import WithProject, Worker, WritingHost

REPORTS = (("01-reproduced.md", "Ran `make total`: it printed 42 where 41 is wanted. The fault is real."),
           ("02-cause.md", "The count starts at one. Shown by printing it before the loop: 1."))


class Reporting(WithProject):
    def test_reports_are_posted_as_the_worker_works_in_their_order(self):
        host = WritingHost([issue(4)])
        [result] = self.once(host, Worker(reports=REPORTS))
        claim, first, second, handoff = host.comments(4)
        self.assertTrue(claim.startswith("**Vesper: claimed**"))
        self.assertRegex(first, r"^\*\*Vesper: note\*\* at 2030-03-06 \d\d:\d\d UTC, run \w+\.\n\nRan `make total`")
        self.assertIn("The count starts at one.", second)
        self.assertTrue(handoff.startswith("**Vesper: handed on**"))
        self.assertEqual(result.reports, 2)
        # They were on the issue before the worker had finished: before the draft was opened.
        kinds = [entry[0] for entry in host.written]
        self.assertLess(kinds.index("comment", 2), kinds.index("draft"))

    def test_a_worker_stopped_at_its_time_has_still_said_what_it_learned(self):
        host = WritingHost([issue(4)])
        self.once(host, Worker(how=OUT_OF_TIME, reports=REPORTS))
        self.assertEqual(len(host.comments(4)), 4)
        self.assertIn("The count starts at one.", host.comments(4)[2])

    def test_a_report_that_looks_private_is_withheld_and_kept(self):
        host = WritingHost([issue(4)])
        self.once(host, Worker(reports=(("01-x.md", "The log is at /home/someone/logs/run.txt"),)))  # made up. private-check: allow
        posted = host.comments(4)[1]
        self.assertIn("**Vesper: note**", posted)
        self.assertIn("withheld", posted)
        self.assertNotIn("someone", posted)
        [record] = list((self.state / "runs").iterdir())
        self.assertIn("someone", (record / "4" / "notes" / "01-x.md").read_text(encoding="utf-8"))

    def test_no_more_reports_than_the_limit_are_posted(self):
        own = self.folder / "own.toml"
        own.write_text("[limits]\nnotes-per-issue = 1\n", encoding="utf-8")
        self.env["VESPER_SETTINGS"] = str(own)
        host = WritingHost([issue(4)])
        [result] = self.once(host, Worker(reports=REPORTS))
        self.assertEqual(result.reports, 1)
        self.assertEqual(len(host.comments(4)), 3)
        self.assertIn("1 more report from the worker were not posted", host.comments(4)[2])

    def test_an_empty_report_and_the_description_are_not_posted_as_reports(self):
        host = WritingHost([issue(4)])
        self.once(host, Worker(reports=(("01-empty.md", "  \n"),), description="What changed."))
        self.assertEqual(len(host.comments(4)), 2)

    def test_the_worker_describes_its_pull_request(self):
        description = ("## What the issue reported\nThe total was 42.\n\n## The cause\nThe count started at one.\n\n"
                       "## The change\nIt starts at nought.\n\n## How it was confirmed\n`make total` printed 41.")
        host = WritingHost([issue(4)])
        self.once(host, Worker(description=description))
        body = [entry for entry in host.written if entry[0] == "draft"][0][3]
        self.assertTrue(body.startswith("**Vesper: draft** for #4, run "))
        self.assertIn(description, body)
        self.assertIn("does not close it", body)
        self.assertIn("has not been verified or reviewed by Vesper", body)

    def test_a_later_run_writes_the_description_again(self):
        host = WritingHost([issue(4)])
        worker = Worker(description="First account.")
        self.once(host, worker)
        worker.description = "Second account."
        self.once(host, worker)
        described = [entry for entry in host.written if entry[0] == "described"]
        self.assertEqual(len(described), 1)
        self.assertEqual(described[0][1], 70)
        self.assertIn("Second account.", described[0][2])
        # A later run that wrote none leaves the earlier one standing.
        worker.description = None
        self.once(host, worker)
        self.assertEqual(len([entry for entry in host.written if entry[0] == "described"]), 1)

    def test_a_worker_that_wrote_no_description(self):
        host = WritingHost([issue(4)])
        self.once(host, Worker())
        self.assertIn("The worker wrote no description of it.", [e for e in host.written if e[0] == "draft"][0][3])

    def test_a_description_that_looks_private_is_withheld(self):
        host = WritingHost([issue(4)])
        self.once(host, Worker(description="See C:\\Users\\someone\\notes.txt"))  # made up. private-check: allow
        body = [entry for entry in host.written if entry[0] == "draft"][0][3]
        self.assertIn("withheld", body)
        self.assertNotIn("someone", body)

    def test_the_worker_is_told_where_to_report_and_may_write_there(self):
        worker = Worker()
        self.once(WritingHost([issue(4)]), worker)
        [order] = worker.orders
        self.assertEqual(order.notes.name, "notes")
        self.assertIn(str(order.notes), order.task)
        self.assertIn("Report as you work.", order.task)
        self.assertIn(task.DESCRIPTION, order.task)
        self.assertNotIn(str(order.folder), str(order.notes))


class AnyCommand(WithProject):
    """A maintainer may let a worker run any command in one project, in their own settings only."""

    def allowed(self, own):
        (self.folder / "own.toml").write_text(own, encoding="utf-8")
        self.env["VESPER_SETTINGS"] = str(self.folder / "own.toml")
        worker = Worker()
        self.once(WritingHost([issue(4)]), worker)
        return worker.orders[0]

    def test_by_default_only_what_a_list_allows(self):
        order = self.allowed("")
        self.assertFalse(order.any_command)
        self.assertIn("run only the commands a list allows", order.task)
        self.assertNotIn("Bash", permissions(order)["allow"])

    def test_for_the_project_the_maintainer_names(self):
        order = self.allowed(f"[[projects]]\npath = '{self.project}'\ncommands = \"any\"\n")
        self.assertTrue(order.any_command)
        self.assertIn("the maintainer has allowed a worker here any command", order.task)
        self.assertNotIn("only the commands a list allows", order.task)
        rules = permissions(order)
        self.assertIn("Bash", rules["allow"])
        # What is Vesper's to do stays refused, and the project's paths are still named.
        self.assertIn("Bash(git push *)", rules["deny"])
        self.assertIn("Bash(gh pr create *)", rules["deny"])

    def test_not_for_another_project(self):
        order = self.allowed(f"[[projects]]\npath = '{self.folder / 'another'}'\ncommands = \"any\"\n")
        self.assertFalse(order.any_command)

    def test_it_is_not_a_projects_to_grant(self):
        (self.project / "vesper.toml").write_text(
            (self.project / "vesper.toml").read_text(encoding="utf-8").replace("contract = 1", 'contract = 1\ncommands = "any"'),
            encoding="utf-8")
        with self.assertRaisesRegex(VesperError, "commands: is not a key"):
            self.once(WritingHost([issue(4)]), Worker())


class LookingIn(unittest.TestCase):
    def test_the_runner_looks_in_while_a_command_runs_and_loses_none_of_what_it_says(self):
        looks = []
        with mock.patch.object(harness, "LOOK_IN_EVERY", 0.3):
            how, seconds, code, out, err = harness.run_until(
                [sys.executable, "-c", "import sys, time; print(sys.stdin.read()); time.sleep(1.5); print('end')"],
                "begin", Path.cwd(), timedelta(seconds=30), look_in=lambda: looks.append(1))
        self.assertEqual((how, code, out.split()), (ENDED, 0, ["begin", "end"]))
        self.assertGreaterEqual(len(looks), 2)

    def test_the_notes_folder_is_one_it_may_read_and_write(self):
        with tempfile.TemporaryDirectory() as folder:
            rules = permissions(Order("t", Path(folder), Engine("claude-code", "opus"), timedelta(minutes=1),
                                      notes=Path(folder) / "notes"))
            self.assertIn(f"Edit({rule_path(str(Path(folder) / 'notes'))}/**)", rules["allow"])

    def test_without_a_notes_folder_nothing_is_said_of_reports(self):
        contract = Contract("vesper.toml", (), (), (), (), {"ready": "agent-ok"}, {}, (), (), None)
        self.assertNotIn("Report as you work", task.text(issue(4), contract, "R1", "vesper/4-x", NOW))


class TheForms(unittest.TestCase):
    """The contract shows the reports and the description's sections as tables; the worker is
    told them from the code. They must be the same lists, in the same order."""

    def rows(self, heading):
        text = (Path(__file__).parent.parent / "docs" / "project-contract.md").read_text(encoding="utf-8")
        table = text[text.index(heading):].split("\n\n")[0]
        return [line.split("|")[1].strip().strip("*") for line in table.splitlines()[2:]]

    def test_the_reports(self):
        self.assertEqual(self.rows("| Report | When |"), [name for name, _, _ in task.REPORTS])

    def test_the_sections_of_a_description(self):
        self.assertEqual(self.rows("| Section | Fix |"), [name for name, _ in task.DESCRIPTION_SECTIONS])

    def test_the_worker_is_told_every_one(self):
        contract = Contract("vesper.toml", (), (), (), (), {"ready": "agent-ok"}, {}, (), (), None)
        told = task.text(issue(4), contract, "R1", "vesper/4-x", NOW, Path("notes"))
        for name, _, _ in task.REPORTS:
            self.assertIn(f"- {name} (", told)
        for name, _ in task.DESCRIPTION_SECTIONS:
            self.assertIn(f"- {name}: ", told)
        self.assertIn("do not write that it fixes or closes the issue", told)
