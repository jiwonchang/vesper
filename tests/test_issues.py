import unittest

from vesper import issues
from vesper.host import Comment
from tests.helpers import BODY, NOW, claim, handoff, issue


class Parts(unittest.TestCase):
    def test_an_issue_with_every_part_may_be_taken(self):
        self.assertEqual(issues.missing(BODY), [])

    def test_headings_for_new_work_and_longer_headings_serve(self):
        body = (BODY.replace("## What is wrong", "### What is wanted")
                    .replace("## How to see it", "## How to see where it stands")
                    .replace("## Done when", "## Done when:"))
        self.assertEqual(issues.missing(body), [])

    def test_a_part_with_no_heading(self):
        body = BODY.replace("## Limits\nNone beyond the project's rules.\n", "")
        self.assertEqual(issues.missing(body), ["Limits (no such heading)"])

    def test_a_part_that_may_be_not_known_must_still_be_there(self):
        body = BODY.replace("## What is known\n_No response_\n", "")
        self.assertEqual(issues.missing(body), ["What is known (no such heading)"])

    def test_a_part_that_must_be_answered_and_is_not(self):
        for nothing in ("", "_No response_", "Not known.", "<!-- say what must be true -->"):
            body = BODY.replace("`make total` prints 41.", nothing)
            self.assertEqual(issues.missing(body), ["Done when (not answered)"], nothing)

    def test_they_are_named_in_the_contracts_order(self):
        self.assertEqual(issues.missing("Something is broken, please fix."), [
            f"{part.name} (no such heading)" for part in issues.PARTS])
        self.assertEqual(issues.PARTS[0].name, "What is wrong, or wanted")

    def test_a_heading_inside_a_block_of_code_is_not_one(self):
        body = BODY.replace("## Context\nThe note on totals.\n", "```\n## Context\nprinted by the tool\n```\n")
        self.assertEqual(issues.missing(body), ["Context (no such heading)"])

    def test_a_part_keeps_the_headings_beneath_it(self):
        body = BODY.replace("`make total` prints 41.", "\n### First\nprints 41\n")
        self.assertEqual(issues.missing(body), [])

    def test_a_heading_that_only_begins_alike_is_another_heading(self):
        body = BODY.replace("## Limits", "## Limitations of the tool")
        self.assertEqual(issues.missing(body), ["Limits (no such heading)"])


class Notes(unittest.TestCase):
    def test_reads_a_claim(self):
        found = issues.note(claim(NOW, run="20300306T030000Z"))
        self.assertEqual((found.kind, found.run, found.at), ("claimed", "20300306T030000Z", NOW))

    def test_reads_what_a_handoff_says_is_owed(self):
        self.assertEqual(issues.note(handoff(NOW, owed="`make live`")).owed, "make live")
        self.assertIsNone(issues.note(handoff(NOW, owed="none")).owed)
        self.assertIsNone(issues.note(handoff(NOW, owed="None.")).owed)

    def test_reads_what_a_not_taken_said_was_missing(self):
        lacking = ["Done when (not answered)", "Limits (no such heading)"]
        found = issues.note(Comment(issues.not_taken_text(NOW, "R7", lacking), NOW, True))
        self.assertEqual((found.kind, found.run), ("not taken", "R7"))
        self.assertEqual(found.missing, issues.said_missing(lacking))

    def test_the_same_words_from_another_account_are_not_vespers(self):
        self.assertIsNone(issues.note(claim(NOW, by_this_account=False)))

    def test_any_other_comment_is_not_vespers(self):
        for body in ("", "Thanks!", "I think **Vesper: claimed** this.", "> **Vesper: claimed** at x, run y."):
            self.assertIsNone(issues.note(Comment(body, NOW, True)), body)

    def test_what_vesper_writes_it_can_read_back(self):
        text = issues.claim_text(NOW, "R1", "vesper/4-fix-the-total")
        self.assertEqual(text, "**Vesper: claimed** at 2030-03-06 03:00 UTC, run R1. Branch `vesper/4-fix-the-total`.")
        self.assertEqual(issues.note(Comment(text, NOW, True)).run, "R1")


class Branches(unittest.TestCase):
    def test_named_for_the_issue_and_a_few_words_of_it(self):
        self.assertEqual(issues.branch(issue(12, title="Fix: the total is one too high (again!)")),
                         "vesper/12-fix-the-total-is-one")

    def test_a_title_with_no_plain_words(self):
        self.assertEqual(issues.branch(issue(3, title="¿¡…!?")), "vesper/3")

    def test_never_long(self):
        name = issues.branch(issue(5, title="internationalisation " * 5))
        self.assertLessEqual(len(name), len("vesper/5-") + 40)
        self.assertFalse(name.endswith("-"))
