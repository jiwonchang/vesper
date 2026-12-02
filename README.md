# Vesper

An agent that works through a repository's backlog while its maintainer is away.

Vesper starts on a schedule, on the maintainer's own computer, and takes up the issues that have been marked for it: features to build, improvements and changes to make, requests to answer, faults to fix, things to measure or read up. It does each in a branch of its own, verifies it, has it reviewed, and reports. When the maintainer comes back there is a report of what was done, what is waiting for a look or a decision, and what was handed on unfinished.

**Status: pre-alpha. Designed, and the first two steps built.** `vesper run --dry` says what a run on a project would do and changes nothing. `vesper run --once` does one run now: it claims each issue it takes, starts one worker on it inside the project, posts the worker's reports on the issue as it works, pushes what the worker committed, opens a draft pull request with the worker's description of the change, and writes a handoff on the issue. Nothing yet verifies or reviews the work, merges anything, or runs by a schedule. The design in full is [docs/design.md](docs/design.md).

## What it is for

Most of a backlog is not hard to do; it is waiting for someone's hours. A good share of it has a clear task and a clear way to tell whether it is done, and can be done unattended. The rest needs taste, judgement or a decision, and Vesper does not pretend otherwise: there it prepares the ground, and the maintainer decides.

So every piece of work ends in one of three ways, and the project says which kinds may end which way:

| Ends as | Meaning | Typical work |
|---|---|---|
| **Done** | Verified, reviewed and merged without the maintainer | A small fix with a test that proves it; a measurement; a written finding |
| **Prepared** | Built and verified as far as it can be, then left for the maintainer to look at and accept | A feature behind a setting that is off by default, with the evidence gathered and how to try it; anything a person has to see or hear |
| **Handed back** | Not done; what was learned is written on the issue | The cause is unclear, the task turned out to need a decision, or time ran out |

A project can start narrow (fixes only, nothing merged) and widen as it comes to trust the results.

## How a run goes

1. **Look.** Is Vesper switched on, is its window open, is the maintainer at work on the computer? If so, yield.
2. **Pick** the first open issue marked for it: critical ones, then work owed from an earlier run, then the oldest.
3. **Claim** it on the issue, so that nothing else takes it.
4. **Work** in a git worktree and branch of its own, under the project's own rules.
5. **Verify** in the way the project says. Work that cannot be shown to be right is not done.
6. **Review** by a second, fresh agent.
7. **Finish** as done, prepared or handed back.
8. **Report.**

**The issue holds the work, not the agent.** A session does not last from one run to the next. Before its window closes Vesper pushes its branch and writes a handoff on the issue: what was tried, what was found, what was ruled out, and the exact next step. The next run reads that and continues. A claim lapses if it is not kept up, work owed from one run comes first in the next, and an issue that resists several runs is handed back.

## The maintainer comes first

- Vesper works only inside its window, and nothing of its is left running outside it. Work that could not finish in time is not started.
- If the maintainer wants something Vesper is using (a test environment, a device, a port), Vesper gives it up at once.
- Vesper never rewrites history, never makes a release, and never takes up an issue that was not marked for it.
- What it may finish as "done" is whatever the project allows, and nothing at all until the maintainer has watched it work for a while.
- A switch turns it on and off.

## How Vesper and a project understand each other

Vesper knows nothing about any project, and a project is free to be as particular as it likes. They meet in a small contract, described in [docs/project-contract.md](docs/project-contract.md):

- **A settings file in the project** (`vesper.toml`) saying which labels mean what, how to build and verify, what may be finished without the maintainer, and which of the project's documents are its rules.
- **A few signals Vesper gives the project's own commands**: that the run is unattended, and the time it must be over by.
- **A few answers those commands give back**: passed, failed, could not run now, gave way to the maintainer.
- **A fixed shape for what is written on an issue**: the claim, the handoff, the result.

Everything else stays the project's own business: its tests, its locks on things only one session may use at a time, its rules about what must never be touched.

## Any model, any harness; easy to set up

Vesper does not contain an agent and is not tied to one. A worker is an agent harness (the program that runs a model with tools) started from the command line; which harness and which model do the work, and which review it, are the maintainer's choice. Its own keeping of time, claims and limits is plain code.

Its settings come in three layers: the ones it ships with (`vesper/config/defaults.toml`), a maintainer's own on their computer, which are never shared, and a project's `vesper.toml`. It is meant to be installed in a few minutes: one install step and a handful of commands (`vesper init`, `doctor`, `on`, `off`, `status`, `run --dry`). See [docs/design.md](docs/design.md), sections 5 and 6.

## Trying what is built

Vesper needs Python 3.11 or later and nothing else of Python's; it reaches GitHub through the `gh` command, under the sign-in already on the computer. In a copy of this repository:

```
python -m vesper run --dry --project <a project that has a vesper.toml>
python -m vesper run --once --project <the project> --issue <a number>
python -m unittest
```

The first says what a run on that project would do and changes nothing. The second does it for one issue: **it writes on the issue, pushes a branch and opens a draft pull request, and it starts an agent that edits files and runs commands on this computer**, within the limits in [docs/design.md](docs/design.md), section 5. Use the first before the second. The third runs Vesper's own tests, which need git and nothing else. `pip install .` puts a `vesper` command on the path instead.

So far the one harness Vesper can start is Claude Code, which must be installed and signed in.

## Reports by mail

Vesper can mail its report, and word of anything critical, to whichever addresses the maintainer names, from an account of the maintainer's own. See [docs/mail.md](docs/mail.md).

## What stays on the maintainer's computer

An address for reports, anything needed to send mail, and any other personal setting live on the maintainer's computer, in files this repository ignores. See "Keeping private things out".

## Keeping private things out

This repository is public. Every commit is checked for personal, private and secret information before it is made (`tools/check-private.ps1`, run by the hooks in `.githooks`): email addresses, a person's home folder in a path, keys and tokens, files that hold settings or secrets, and anything on a list the maintainer keeps on their own computer. Turn the hooks on once in a clone:

```
git config core.hooksPath .githooks
git config user.email <id>+<login>@users.noreply.github.com
```

## Plan

The order of building, and the list of things an unattended agent must get right (safety, reliability, cost, working with people, scale), are in [docs/design.md](docs/design.md), sections 7 and 8.

## Licence

MIT. See [LICENSE](LICENSE).
