from datetime import timedelta

from vesper import contract, issues, pick, settings
from vesper.host import Comment
from tests.helpers import BODY, NOW, WithFolder, ago, claim, handoff, issue


class Picking(WithFolder):
    def setUp(self):
        super().setUp()
        self.contract = contract.load(self.project(), self.env)
        self.limits = settings.load(self.contract.gives, env=self.env).limits     # two issues in a run

    def decide(self, *found):
        return pick.decide(list(found), self.contract, self.limits, NOW)

    def one(self, found):
        return self.decide(found)[0]

    def test_the_oldest_first(self):
        decisions = self.decide(issue(1, opened=ago(days=2)), issue(2, opened=ago(days=9)))
        self.assertEqual([(d.issue.number, d.what) for d in decisions], [(2, pick.TAKE), (1, pick.TAKE)])
        self.assertIn("by age", decisions[0].why)

    def test_critical_then_owed_then_lapsed_then_by_age(self):
        self.limits = settings.load({"limits": {"issues-per-run": 9}}, env=self.env).limits
        oldest = issue(1, opened=ago(days=90))
        lapsed = issue(2, labels=("agent-ok", "taken"), comments=[claim(ago(days=3), "R2")])
        owed = issue(3, comments=[claim(ago(days=2)), handoff(ago(days=1, hours=20), "R3", owed="`make live`")])
        critical = issue(4, labels=("agent-ok", "urgent"), opened=ago(hours=1))
        decisions = self.decide(oldest, lapsed, owed, critical)
        self.assertEqual([d.issue.number for d in decisions], [4, 3, 2, 1])
        self.assertEqual([d.order for d in decisions], [pick.CRITICAL, pick.OWED, pick.LAPSED, pick.BY_AGE])
        self.assertIn("`make live`", decisions[1].why)
        self.assertIn("run R2", decisions[2].why)

    def test_no_more_than_the_limit_in_one_run(self):
        decisions = self.decide(issue(1), issue(2), issue(3))
        self.assertEqual([(d.issue.number, d.what) for d in decisions],
                         [(3, pick.TAKE), (2, pick.TAKE), (1, pick.LEAVE)])
        self.assertIn("at most 2", decisions[2].why)

    def test_an_issue_that_waits_for_a_person_is_left(self):
        self.assertEqual(self.one(issue(1, labels=("agent-ok", "needs-person"))).what, pick.LEAVE)
        self.assertEqual(self.one(issue(1, labels=("agent-ok", "to-look-at"))).what, pick.LEAVE)
        # Even a critical one.
        self.assertEqual(self.one(issue(1, labels=("agent-ok", "urgent", "needs-person"))).what, pick.LEAVE)

    def test_a_claim_holds_until_a_day_has_passed_without_a_word(self):
        held = issue(1, labels=("agent-ok", "taken"), comments=[claim(ago(hours=23))])
        self.assertEqual(self.one(held).what, pick.LEAVE)
        self.assertIn("lapses at 2030-03-06 04:00 UTC", self.one(held).why)
        kept_up = issue(1, labels=("agent-ok", "taken"),
                        comments=[claim(ago(days=3)), Comment("Still at it.", ago(hours=2), True)])
        self.assertEqual(self.one(kept_up).what, pick.LEAVE)
        lapsed = issue(1, labels=("agent-ok", "taken"), comments=[claim(ago(hours=25))])
        self.assertEqual((self.one(lapsed).what, self.one(lapsed).order), (pick.TAKE, pick.LAPSED))

    def test_a_claim_that_is_not_vespers_is_another_sessions(self):
        by_hand = issue(1, labels=("agent-ok", "taken"))
        self.assertIn("another session", self.one(by_hand).why)
        # Vesper's words typed by someone else do not make a claim of Vesper's, however old.
        typed = issue(1, labels=("agent-ok", "taken"), comments=[claim(ago(days=30), by_this_account=False)])
        self.assertEqual(self.one(typed).what, pick.LEAVE)

    def test_a_handoff_lets_go_even_if_the_label_stayed(self):
        handed = issue(1, labels=("agent-ok", "taken"), comments=[claim(ago(hours=5)), handoff(ago(hours=4))])
        self.assertEqual((self.one(handed).what, self.one(handed).order), (pick.TAKE, pick.BY_AGE))

    def test_an_issue_that_lacks_parts_is_not_taken_and_told_once(self):
        body = BODY.replace("## Limits\nNone beyond the project's rules.\n", "")
        first = self.one(issue(1, body=body))
        self.assertEqual((first.what, first.lacking, first.say_so),
                         (pick.NOT_TAKEN, ("Limits (no such heading)",), True))
        said = Comment(issues.not_taken_text(ago(days=1), "R1", list(first.lacking)), ago(days=1), True)
        again = self.one(issue(1, body=body, comments=[said]))
        self.assertEqual((again.what, again.say_so), (pick.NOT_TAKEN, False))
        self.assertIn("run R1 has said so already", again.why)
        # Edited, and now lacking something else: that is said.
        other = self.one(issue(1, body=BODY.replace("## Context\nThe note on totals.\n", ""), comments=[said]))
        self.assertEqual((other.what, other.say_so), (pick.NOT_TAKEN, True))
        # Edited and whole: taken.
        self.assertEqual(self.one(issue(1, comments=[said])).what, pick.TAKE)

    def test_an_issue_that_resists_the_set_number_of_runs_is_handed_back(self):
        self.limits = settings.load({"limits": {"runs-before-handing-back": 2}}, env=self.env).limits
        once = [claim(ago(days=5)), handoff(ago(days=4, hours=20))]
        twice = once + [claim(ago(days=3)), handoff(ago(days=2, hours=20))]
        self.assertEqual(self.one(issue(1, comments=once)).what, pick.TAKE)
        resisted = self.one(issue(1, comments=twice))
        self.assertEqual(resisted.what, pick.HAND_BACK)
        self.assertIn("`needs-person`", resisted.why)
        # Handed back, answered by the maintainer and made ready again: the count starts again.
        result = Comment("**Vesper: handed back** at some time, run R3.\n\nWhat was done: nothing.", ago(days=2), True)
        self.assertEqual(self.one(issue(1, comments=twice + [result])).what, pick.TAKE)

    def test_handing_back_does_not_use_up_the_runs_limit(self):
        self.limits = settings.load({"limits": {"issues-per-run": 1, "runs-before-handing-back": 1}}, env=self.env).limits
        resisted = issue(1, opened=ago(days=50), comments=[claim(ago(days=5)), handoff(ago(days=4))])
        decisions = self.decide(resisted, issue(2))
        self.assertEqual([(d.issue.number, d.what) for d in decisions], [(2, pick.TAKE), (1, pick.HAND_BACK)])

    def test_a_project_without_the_labels_it_need_not_have(self):
        least = 'contract = 1\n[labels]\nready = "agent-ok"\nclaimed = "b"\nprepared = "c"\nhands-off = "d"\n'
        self.contract = contract.load(self.project(least), self.env)
        self.assertEqual(self.one(issue(1, labels=("agent-ok", "urgent"))).order, pick.BY_AGE)
