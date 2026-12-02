"""Which issues a run takes, in what order, and what becomes of the rest (docs/design.md,
section 2, step 2). Plain rules over labels, comments and times: no judgement, no model.
"""

from dataclasses import dataclass
from datetime import datetime

from vesper import issues, when
from vesper.contract import Contract
from vesper.host import Issue
from vesper.settings import Limits

TAKE, LEAVE, NOT_TAKEN, HAND_BACK = "take", "leave", "not taken", "hand back"

# The order of taking: the lower goes first, and within one the older issue.
CRITICAL, OWED, LAPSED, BY_AGE = 0, 1, 2, 3


@dataclass(frozen=True)
class Decision:
    issue: Issue
    what: str
    why: str
    order: int = BY_AGE
    lacking: tuple[str, ...] = ()    # for "not taken": the parts the issue lacks
    say_so: bool = False             # for "not taken": whether a comment is to be written


def _judge(issue: Issue, contract: Contract, limits: Limits, now: datetime) -> Decision:
    labels = contract.labels
    if labels["hands-off"] in issue.labels:
        return Decision(issue, LEAVE, f"it carries `{labels['hands-off']}`: it waits for a person")
    if labels["prepared"] in issue.labels:
        return Decision(issue, LEAVE, f"it carries `{labels['prepared']}`: it waits for the maintainer to look")

    all_notes = issues.notes(issue)
    standings = [note for note in all_notes if note.kind in issues.STANDINGS]
    last = standings[-1] if standings else None

    lapsed = False
    if labels["claimed"] in issue.labels:
        if last is None or last.kind not in ("claimed", "handed on"):
            return Decision(issue, LEAVE, f"it carries `{labels['claimed']}` and no claim of Vesper's: "
                                          "another session has it")
        if last.kind == "claimed":
            last_word = max(comment.at for comment in issue.comments if comment.at >= last.at)
            lapses = last_word + limits.claim_lapses_after
            if now < lapses:
                return Decision(issue, LEAVE, f"run {last.run} has claimed it; the claim lapses at "
                                              f"{when.stamp(lapses)} if nothing more is written")
            lapsed = True
        # A handoff lets go of the claim, whether or not the label came off with it.

    lacking = issues.missing(issue.body)
    if lacking:
        said = [note for note in all_notes if note.kind == "not taken"]
        already = bool(said) and said[-1].missing == issues.said_missing(lacking)
        why = (f"run {said[-1].run} has said so already; nothing is written again until the issue changes"
               if already else "it lacks parts the contract asks for")
        return Decision(issue, NOT_TAKEN, why, lacking=tuple(lacking), say_so=not already)

    handed_on = 0
    for note in reversed(standings):
        if note.kind != "handed on" and note.kind != "claimed":
            break
        handed_on += note.kind == "handed on"
    if handed_on >= limits.runs_before_handing_back:
        return Decision(issue, HAND_BACK, f"{handed_on} runs have ended without a result, and the limit is "
                                          f"{limits.runs_before_handing_back}: it goes to `{labels['hands-off']}` "
                                          "with a summary of where it stands")

    if "critical" in labels and labels["critical"] in issue.labels:
        return Decision(issue, TAKE, f"it carries `{labels['critical']}`: critical issues go first", CRITICAL)
    if last is not None and last.kind == "handed on" and last.owed:
        return Decision(issue, TAKE, f"run {last.run} handed it on with its verification owed: `{last.owed}`", OWED)
    if lapsed:
        return Decision(issue, TAKE, f"run {last.run} claimed it and the claim has lapsed", LAPSED)
    return Decision(issue, TAKE, f"by age: it was opened on {issue.opened.date().isoformat()}", BY_AGE)


def decide(found: list[Issue], contract: Contract, limits: Limits, now: datetime) -> list[Decision]:
    """A decision for every issue: those taken first, in the order of taking."""
    decisions = [_judge(issue, contract, limits, now) for issue in found]
    takes = sorted((decision for decision in decisions if decision.what == TAKE),
                   key=lambda decision: (decision.order, decision.issue.opened, decision.issue.number))
    over = [Decision(decision.issue, LEAVE, f"not in this run: at most {limits.issues_per_run} issues are "
                                            f"taken in one, and it comes after them ({decision.why})")
            for decision in takes[limits.issues_per_run:]]
    rest = sorted((decision for decision in decisions if decision.what != TAKE),
                  key=lambda decision: decision.issue.number)
    return takes[:limits.issues_per_run] + over + rest
