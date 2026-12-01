# Vesper

An agent that works through a repository's issues while its owner is away.

Vesper starts on a schedule, on the owner's own computer, picks up issues that have been marked safe for unattended work, and does them one at a time: in a branch of its own, tested, reviewed, and reported on. When the owner comes back there is a report of what was done, what is waiting for a decision, and what was handed on unfinished.

**Status: designed, not yet built.** This repository holds the design and will hold the runner. Nothing here runs yet.

## Why

Faults pile up, and checking fixes is not how the owner wants to spend the hours at the desk. Much of that work has a clear task and a clear test, and can be done unattended. The rest (anything that needs taste, judgement or a decision) cannot, and Vesper does not try: it prepares, and the owner decides.

## How it works

**The tracker is GitHub Issues.** Labels say what Vesper may touch:

| Label | Meaning |
|---|---|
| `night-ok` | Safe to work on unattended: a clear task and a way to prove the result |
| `needs-owner` | Needs the owner's judgement or decision. Vesper leaves it alone |
| `needs-game-test`, or a project's own equivalent | Must be verified in the project's real environment before it can be merged |
| `critical` | Taken first; the owner is told at once |
| `in-progress` | Claimed by a session |
| `ready-for-your-eye` | Prepared and waiting for the owner to look |

**One run:**

1. **Look.** Is Vesper switched on, is its window open, is the owner at work on the computer? If the owner is, yield.
2. **Pick** the first open `night-ok` issue: critical ones, then work owed from an earlier run, then the oldest.
3. **Claim** it on the issue, so that nothing else takes it.
4. **Work** in a git worktree and branch of its own, under the project's own rules.
5. **Verify** with the test the issue names. A fix that cannot be shown to work is not a fix.
6. **Review** by a second, fresh agent.
7. **Finish:** merge it (only a narrow class of change, and only where the project allows), or open a pull request for the owner, or write up what was found and let the issue go.
8. **Report.**

**The issue owns the work, not the agent.** A session does not last from one run to the next. Before its window closes Vesper pushes its branch and writes a handoff on the issue: what was tried, what was found, what was ruled out, and the exact next step. The next run reads that and continues. A claim lapses if it is not kept up, and an issue that resists several runs is handed back to the owner.

**The owner comes first.**

- Vesper works only inside its window, and nothing of its is left running outside it. Work that could not finish in time is not started.
- If the owner wants a shared resource Vesper is using, Vesper gives it up at once.
- Vesper never rewrites history, never makes a release, and never works on an issue it was not given.
- A switch turns it on and off.

**What it may merge is narrow, and comes after a trial.** At first Vesper merges nothing: it opens pull requests and the owner judges its work. After that, only small, verified, reviewed fixes to issues marked for it. Everything else waits for the owner.

**Work short of a merge.** Features mostly need the owner's eye. Vesper can still read and write things up, measure, write tests and tools, and build a decided feature behind a setting that is off by default, with the evidence gathered, for the owner to try and judge.

## What a project provides

Vesper is meant to work on more than one repository. A project says how it is to be treated in a settings file of its own:

- which labels mean what, and what may be merged without the owner;
- how to build and test, and which tests need a resource that only one session can use at a time;
- the project's rules, which Vesper follows as any session there would.

The project keeps what is particular to it (its tests, its locks, its rules). Vesper keeps what is the same everywhere: the schedule and its window, the switch, the claim and the handoff, the review, and the report.

## What is on the owner's computer and never here

The owner's address for reports, anything needed to send mail, and any other personal setting live on the owner's computer, in files this repository ignores.

## Keeping private things out

This repository is public. Every commit is checked for personal, private and secret information before it is made (`tools/check-private.ps1`, run by the hooks in `.githooks`): email addresses, a person's home folder in a path, keys and tokens, files that hold settings or secrets, and anything on a list the owner keeps on their own computer. Turn the hooks on once in a clone:

```
git config core.hooksPath .githooks
git config user.email <id>+<login>@users.noreply.github.com
```

## Plan

1. The runner: the schedule, the window and its hard stop, the switch.
2. The coordinator: pick, claim, hand over; one worker to begin with.
3. The review and the report.
4. A trial on one project, merging nothing.
5. Merging for the narrow class; more than one worker at a time, with a queue for shared resources.
