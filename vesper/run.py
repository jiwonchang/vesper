"""A run (docs/design.md, section 2). So far only the dry one: it reads the settings and the
project's contract, looks at the issues, and says what a run would do and why. It changes
nothing: it writes no label, comment, branch or file, and starts no worker.
"""

from datetime import datetime
from pathlib import Path

from vesper import STAGE, __version__, contract as contracts, issues, pick, settings as all_settings, when, window
from vesper.host import MOST_ISSUES, GitHub


def dry(project: Path, now: datetime, env: dict | None = None, host=None, say=print,
        own_file: Path | None = None) -> None:
    """`project` is the root of the repository; `now` carries its zone."""
    contract = contracts.load(project, env)
    settings = all_settings.load(contract.gives, env, own_file)
    host = host or GitHub(project)
    repository = host.repository()
    found = host.open_issues(contract.labels["ready"])
    run = when.run_id(now)

    say(f"Vesper {__version__} ({STAGE}): a dry run on {repository.name}.")
    say("It changes nothing: no label, no comment, no branch, no file. No worker is started.")
    say(f"Run {run}.")

    say("")
    say("Settings")
    say(f"  As it comes:        {settings.defaults_file}")
    say(f"  The maintainer's:   {settings.own_file or 'none found (looked for ' + settings.own_looked_for + ')'}")
    gave = f"; it sets {', '.join(settings.project_gave)}" if settings.project_gave else ""
    say(f"  The project's:      {contract.file} (contract {contracts.NUMBER}){gave}")
    for name, documents in (("Rules", contract.rules), ("Guide", contract.guide)):
        if not documents:
            say(f"  {name}:              none named")
        for document in documents:
            there = "" if (project / document).is_file() else "   <- not found in the project"
            say(f"  {name}:              {document}{there}")

    say("")
    say("1. Look")
    say("  The switch: not built yet. A real run would ask it first.")
    _say_window(project, settings, now, say)
    say("  Whether the maintainer is at work on the computer: not built yet; nothing is checked.")

    decisions = pick.decide(found, contract, settings.limits, now)
    takes = [decision for decision in decisions if decision.what == pick.TAKE]
    say("")
    say("2. Pick")
    count = f"{len(found)} open issue{'' if len(found) == 1 else 's'}"
    say(f"  {count} carry `{contract.labels['ready']}`."
        + (f" There may be more: only the first {MOST_ISSUES} are read." if len(found) >= MOST_ISSUES else ""))
    groups = (
        (pick.TAKE, f"Would take, in this order (at most {settings.limits.issues_per_run} in a run):"),
        (pick.HAND_BACK, "Would hand back:"),
        (pick.NOT_TAKEN, "Would not take:"),
        (pick.LEAVE, "Would leave:"),
    )
    for what, heading in groups:
        chosen = [decision for decision in decisions if decision.what == what]
        if not chosen:
            continue
        say(f"  {heading}")
        for decision in chosen:
            say(f"    #{decision.issue.number} {decision.issue.title}")
            say(f"        because {decision.why}")
            if decision.lacking:
                say(f"        missing: {issues.said_missing(list(decision.lacking))}")
            if decision.say_so:
                say(f"        would write: {issues.not_taken_text(now, run, list(decision.lacking))}")
    if not takes:
        say("  Nothing would be taken.")

    say("")
    say("3. Claim, work, verify, review, finish")
    if not takes:
        say("  Nothing to do.")
    else:
        same = (settings.lead.harness, settings.lead.model) == (settings.reviewer.harness, settings.reviewer.model)
        say(f"  One worker for each issue, started inside the project: {settings.lead.said()}."
            + (f" An issue it could not finish is led next time by {settings.lead_steps_up_to}."
               if settings.lead_steps_up_to else ""))
        say(f"  The review: {settings.reviewer.said()}"
            + (": the same harness and model as the worker, where a different one would see more." if same else "."))
        _say_verifications(contract, say)
        if settings.trial:
            finish = "prepared at most. The trial is on, so nothing is merged by Vesper."
        else:
            kinds = ", ".join(done.kind for done in contract.done) or "none"
            finish = (f"prepared. Kinds that may be finished as done here: {kinds}; how an issue's kind "
                      "is told is not yet settled, so nothing is finished as done.")
        for decision in takes:
            issue = decision.issue
            branch = issues.branch(issue)
            say("")
            say(f"  #{issue.number} {issue.title}")
            say(f"    Claim:   the label `{contract.labels['claimed']}`, and the comment")
            say(f"             {issues.claim_text(now, run, branch)}")
            say(f"    Work:    in a worktree of its own, on the branch `{branch}` from `{repository.main_branch}`")
            if "live-check" in contract.labels and contract.labels["live-check"] in issue.labels:
                say(f"    Verify:  it carries `{contract.labels['live-check']}`, so it is not done until it "
                    "has been verified in the real environment")
            say(f"    Finish:  {finish}")

    say("")
    say("4. Report")
    say(f"  Kept: {settings.report_keep}. Sent: {settings.report_send}.")
    say("")
    say("Not built yet, and so only described above: claiming, the worker and its harness, "
        "verification, the review, finishing and the report.")


def _say_window(project: Path, settings, now: datetime, say) -> None:
    local = now.astimezone().replace(tzinfo=None)
    entry = window.entry_for(project, settings)
    if entry is None:
        say("  The window: this repository is not among the projects in the maintainer's settings, "
            "so no window is its. A scheduled run would never come here.")
        return
    its = [each for each in settings.windows if each.name in entry.windows]
    if not its:
        say("  The window: the maintainer's settings give this project no window. "
            "A scheduled run would never come here.")
        return
    for each in its:
        end = window.closes(each, local)
        if end:
            last_start = end - settings.limits.stop_new_work_before_end
            say(f"  The window: {window.said(each)} is open until {end:%H:%M}. "
                f"Nothing new is started after {last_start:%H:%M}.")
            return
    say(f"  The window: closed now ({local:%a %H:%M}). This project's: "
        + "; ".join(window.said(each) for each in its) + ".")
    say("              A real run would stop here. The dry run goes on, to show what one would do.")


def _say_verifications(contract, say) -> None:
    if not contract.verify:
        say("  The project names no way to verify. Work that cannot be shown to be right is not done, "
            "so everything would be handed back.")
        return
    say("  The project's verifications, each told the time to be over by:")
    for each in contract.verify.values():
        turn = ", one session at a time" if each.exclusive else ""
        say(f"    {each.name}: `{each.run}` (at most {when.say_length(each.longest)}{turn})")
    for name, purpose in (("everything", "that nothing else broke"), ("clean", "what static analysis reports")):
        if name in contract.verify:
            say(f"  `{name}` is run before the change and after it, to show {purpose}.")
        else:
            say(f"  There is no `{name}`: {purpose} is not measured here.")
