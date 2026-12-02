# The contract between Vesper and a project

Vesper is general; a project is particular. This page is everything the two have to agree on, and it is deliberately small. Whatever is not here is the project's own business.

**Status: partly built.** Vesper reads `vesper.toml`, checks issues for their parts (part 5), writes the claim, the "not taken", a worker's reports and the handoff (part 4), and sets the two signals of part 2 for a worker. It does not yet run a project's verification itself, so nothing reads the answers of part 3, and no result is written. The contract will change as the runner is built and first used; the number at the top of the file says which form a project wrote for.

There are six parts: the settings file, the two directions of signals, the comments Vesper writes, what an issue must say, and the working guide a project keeps.

## 1. The settings file: `vesper.toml`

At the root of the project's repository. It answers the questions Vesper cannot answer by itself.

```toml
contract = 1

# The documents that are this project's rules. Every worker and reviewer is told to read them
# before it does anything, whatever its harness loads by itself.
rules = ["CLAUDE.md", "docs/process.md"]

# The project's working guide (part 6): how to build, run, test and diagnose here. Read before
# any work is started.
guide = ["docs/testing.md", "docs/environment.md"]

# What a worker may read outside the repository, and what it may never touch. Paths on the
# maintainer's computer may be given through environment variables, so that none is written here.
reads = ["${VENDOR_SOURCE}"]      # read only; nothing from it is copied into the repository
never = ["${PRODUCTION_DATA}"]

# Where the project keeps its record of changes, if work is to add a line to it.
changelog = "CHANGELOG.md"

# What the project calls each thing. The left side is fixed; the right side is the project's
# own label, so a project that already has labels keeps them. The first four must be given;
# the last two only by a project that has such a thing.
[labels]
ready = "agent-ok"                # Vesper may take this issue
claimed = "in-progress"           # a session has it
prepared = "ready-for-review"     # built, and waiting for the maintainer to look
hands-off = "needs-maintainer"    # needs a person's judgement or decision; Vesper leaves it
live-check = "needs-live-test"    # must be verified in the real environment before it is done
critical = "critical"             # taken first; the maintainer is told at once

# How to verify. Each is a command run from the repository's root, with the longest it may take.
[verify.quick]                    # needs nothing shared; may run at any time
run = "npm test"
longest = "5m"

[verify.live]                     # needs something only one session may use at a time
run = "scripts/test-on-device.sh"
longest = "10m"
exclusive = true                  # the project's own command does the taking of turns (part 2)

[verify.everything]               # the whole of the project's checks, to show nothing else broke
run = "npm run test:all"
longest = "20m"

[verify.clean]                    # static analysis and the linter; Vesper compares before and after
run = "npm run lint -- --format json"
longest = "5m"

# How each kind of work may end. Nothing is "done" without the maintainer unless it is listed.
[finish]
trial = true                      # while true, nothing is "done": all of it is prepared

[[finish.done]]                   # verified, reviewed and merged by Vesper
kind = "fix"
needs = ["quick", "live"]         # which verifications must pass
largest-change = 200              # lines; beyond this it is prepared instead
never-touching = [                # paths that always wait for the maintainer
  "src/billing/**",
  "docs/rules/**",
]

[[finish.prepared]]               # everything else that is marked ready
kind = "feature"

[[finish.prepared]]
kind = "improvement"

# How much, and when.
[limits]
issues-per-run = 3
runs-before-handing-back = 3      # an issue that resists this many runs goes to hands-off
```

A worker always may read the whole repository, and writes only in its own worktree; `reads` adds to the first and nothing adds to the second.

**A project need not write all of it.** The least is `contract` and the four labels that must be given. Without a `finish.done` section nothing is ever merged by Vesper; without `verify.live` there is nothing exclusive to take turns at; without `verify.everything` or `verify.clean` the measure that rests on it reads "not measured here"; with no `verify` at all nothing can be shown to be right, so everything is handed back.

**The file is TOML, and is read strictly.**

- Plain keys (`contract`, `rules`, `guide`, `reads`, `never`, `changelog`) come before the first `[table]`: after a table's heading, a key belongs to that table.
- Text goes in double quotes. A Windows path goes in single quotes, so that its backslashes are taken as they are: `'C:\Tools\thing'`.
- A length of time is a number and a unit: `"90s"`, `"5m"`, `"2h"`, `"1d"`.
- A verification's `run` is also a command a worker may run, with any options after it. What else a worker may run is whatever the project's own settings for the harness allow (Vesper's `docs/design.md`, section 5).
- A key Vesper does not know, a value of the wrong kind, a `needs` that names no verification, one label given for two things, or an environment variable that is not set: each has the file refused, with everything wrong in it said at once. Nothing is passed over, because a mistyped key here does harm quietly.
- Of Vesper's settings a project may set `limits.issues-per-run`, `limits.runs-before-handing-back`, `limits.new-issues-per-run` and `finish.trial`. Anything else is the maintainer's to set, and what is personal (windows, paths on a computer) is refused here.

## 2. What Vesper tells the project's commands

When Vesper runs any of the project's commands, and when it starts a worker (so that every command the worker runs has them too), it sets two environment variables. A project's scripts may use them or ignore them.

| Variable | Meaning |
|---|---|
| `VESPER_UNATTENDED=1` | Nobody is at the computer. A command that holds something the maintainer may want should be ready to give it up. |
| `VESPER_MUST_FINISH_BY=<ISO 8601 time>` | The run's window closes then. A command that could not finish by then should not start, and one still going at that time should stop. |

The taking of turns at something exclusive belongs to the project, because only the project knows what the thing is: a device, a licence, a single test environment. The usual shape is a lock that the project's own test command takes, which waits for a while, gives up if it cannot get it in time, and gives way to a session that is not unattended. Vesper does not reach into it; it only needs the answers in part 3.

## 3. What the project's commands tell Vesper

By exit code, so that any language can speak it.

| Exit code | Meaning | What Vesper does |
|---|---|---|
| 0 | Passed | Goes on |
| 1 | Failed: the work is not right | Treats the work as not done; tries again or hands back |
| 2 | Could not run now: what it needs is in use, or there is not time left | Nothing was learned. Does something else and tries later; if the window is closing, hands on with the verification owed |
| 3 | Gave way: it was running and stopped for the maintainer, or because its time was up | The same as 2 |
| anything else | The command itself broke | Reports it; does not count it against the work |

The difference between 1 and the rest matters most: a test that could not run says nothing about the change, and must never be read as a failure of it or as a pass.

## 4. What is written on an issue

Each comment Vesper writes has a fixed first line, so that the next run, a person, or another tool can find it.

**The claim**, when work starts:

```
**Vesper: claimed** at <time>, run <id>. Branch `<branch>`.
```

**A report**, as often as a worker has something to say while it works:

```
**Vesper: note** at <time>, run <id>.

<the worker's own words: a test and what it showed, a suspicion, the cause, a change tried, the fix and how it was confirmed, a fault found outside the task>
```

A report begins with its kind. The kinds, and which work has them (the maintainer's decision, 2026-12-01):

| Report | When | What it holds | Fix | Improvement | New feature | Change |
|---|---|---|---|---|---|---|
| **Understanding** | At the start | How the task is read, what "done" will be checked by, the first step | yes | yes | yes | yes |
| **Starting point** | Before any change | The fault reproduced (command, output); or the measurement as it stands; or what exists today and where the work attaches | reproduced | baseline | what exists | present behaviour, what depends on it |
| **Test or check** | Each one that taught something | What was run, what it showed, what that means | yes | yes | yes | yes |
| **Suspicion** | Taken up or dropped | The suspected cause or limit, the evidence, how it will be tested; or why it was dropped | cause | what limits it | no | no |
| **Cause** | Once established | The cause and the proof of it; since when, if known | yes | if there is one | no | no |
| **Approach** | Before building | The design chosen, the others weighed, why this one | if not obvious | yes | yes | yes |
| **Attempt** | Each change tried | What was changed, the result, kept or undone | yes | yes | yes | yes |
| **Progress** | A part works | Which part, how that was shown, what remains | no | yes | yes | yes |
| **Confirmed** | The work meets "Done when" | The commands, before and after, and that nothing else broke | yes | same conditions, before and after | each "Done when" line answered | what still behaves as before |
| **Found elsewhere** | When seen | A fault or piece of work outside the task | yes | yes | yes | yes |
| **Stuck** | When it happens | What was refused or cannot be decided, and what is needed from the maintainer | yes | yes | yes | yes |
| **Records** | Near the end | The tests, notes and release line added or changed | yes | yes | yes | yes |

Vesper does not yet know which kind of work an issue is, so the worker is given all of them and writes those that fit.

**The handoff**, when a run ends with the work unfinished (and, until Vesper verifies work itself, whenever a worker has been at an issue):

```
**Vesper: handed on** at <time>, run <id>. Branch `<branch>`, pull request #<n> (draft).

Tried: ...
Found: ...
Ruled out: ...
Verification owed: <the exact command, or "none">
Next step: ...

- <anything the runner has to add: how the worker ended, what was left uncommitted, what its permissions refused, what the run cost>
```

"Tried" to "Next step" are the worker's own words, and nothing in them has been checked. A part of them that seems to hold something private is replaced by a line saying so.

**The result**, when the work ends:

```
**Vesper: done** | **prepared** | **handed back** at <time>, run <id>.

What was done: ...
How it was verified: <command and what it showed; who wrote the test that proves it>
Not verified: ...
Nothing else broken: <the project's whole verification, before and after>
Size: <lines and files changed>
Clean: <what static analysis reports on the changed lines; unused code left: none | ...>
Review: <what the reviewer raised, and what became of each point>
Cost: <time from claim to result; spent; the model that led it, and whether it had stepped up>
For the maintainer: <how to try it; what to decide> (prepared and handed back only)
```

The lines from "Nothing else broken" to "Cost" are Vesper's measures of its own work (its `docs/process.md`, section 5). They come from the project's commands and from the reviewer, not from the worker's own account. A project that has no static analysis gives no `verify.clean` in `vesper.toml`, and that line then reads "not measured here".

A claim with no later comment for a day has lapsed, and the issue may be taken again. A handoff lets go of the claim: the claimed label comes off with it, and the issue may be taken by the next run whether or not it did.

**A draft pull request** is opened by Vesper as soon as a worker has committed anything. It is titled `Vesper: <the issue's title>`, begins `**Vesper: draft** for #<n>, run <id>.`, then holds the worker's own description of the change (what was reported, the cause, the change, how it was confirmed, what was not tested), and ends by saying that it does not close the issue and that nothing in it has been verified. A later run's description replaces an earlier one's.

What the worker's description holds, by the kind of work:

| Section | Fix | Improvement | New feature | Change |
|---|---|---|---|---|
| **What was asked** | The fault as reported, and the issue | What was to be better, and by how much | What was to exist | What was to behave differently, and why |
| **What was found** | The cause, and how it was established | The baseline, and what limited it | The design, and the alternatives weighed | What depended on the old behaviour |
| **What changed** | The change, and why that way | The same | The parts added, and how they fit | The same, with what was removed |
| **How it was confirmed** | The reproduction before and after | The measurement before and after, same conditions | Tests added, each "Done when" line answered | Tests, and what was shown to be unchanged |
| **How to try it** | The command that showed the fault | The command that measures it | The steps, and the setting if it is off by default | The steps |
| **Effect on users** | None, or what they will notice | What they will notice | A new setting or default; anything to migrate | What breaks or must be changed by them |
| **Not tested, and risks** | yes | yes | yes | yes |
| **Records updated** | yes | yes | yes | yes |
| **For the maintainer** | What to decide; faults found elsewhere | The same | The same, and anything of look or feel | The same |

A project's own rules for a pull request come first; these sections are what Vesper asks for besides.

Vesper counts a comment as its own only if it has one of these first lines **and** was written by the account Vesper acts under. The same words typed by anybody else are an ordinary comment.

**An issue Vesper opens** for something found outside its task has the parts of part 5 and begins:

```
**Vesper: found** at <time>, run <id>, while working on #<n>.
```

It carries the project's label for its kind and never the ready label.

## 5. What an issue must say

An issue is the whole of what a worker is given. It starts with no memory of the project and nobody to ask, so an issue that would do for a colleague down the corridor will not do here. **Vesper takes an issue only if it has these parts**; the project's issue forms should have the same headings.

| Part | What it holds | May it be "not known"? |
|---|---|---|
| **What is wrong, or wanted** | What happens and what should; the exact error text; since when. For new work: what is to exist | No |
| **How to see it** | The command or the steps that show it, and what to look for in the result. "Seen once", with where, if it could not be repeated | No |
| **What is known** | The cause, and how it is known: measured, read from the code, or guessed. What was tried and why it failed | Yes; then the work begins with diagnosis |
| **Where to begin** | The first thing to run or read; the tools that fit this problem and the report or log lines that bear on it. Only what is particular to this issue: the general how-to is the guide (part 6) | Yes |
| **Suggested approach** | The change proposed, if there is one. A suggestion, not an order: the worker says so if it finds better | Yes |
| **Done when** | Statements that can be checked: the command, and what its result must show. Where a person must judge, what they are to look at | No |
| **Limits** | What must not be changed, and which decisions are not the worker's to take | No ("none beyond the project's rules" is an answer) |
| **Context** | Links to the documents, sections, pull requests and runs behind it | No |

How it is used:

- **Before claiming**, Vesper checks the parts are there. This is a check of form, done by the runner's code, not a judgement by a model:
  - Each part is a heading of the issue (`#` to `######`) that begins with the part's name; for the first two parts, with "What is wrong" or "What is wanted", and with "How to see". Capitals and punctuation do not matter, and more words may follow ("How to see where it stands"). A heading inside a block of code is not one.
  - All eight headings must be there. Under one that may be "not known", anything or nothing will do. Under the others there must be an answer: nothing, "not known", "unknown", or the "_No response_" an issue form leaves in an empty part, is not one.
- **An issue that fails it is not taken and not guessed at.** Vesper writes once what is missing, in the fixed form below, and leaves the issue as it is. Every run looks again; it writes again only when what is missing has changed.

  ```
  **Vesper: not taken** at <time>, run <id>. Missing: <part> (no such heading | not answered); <part> (...).
  ```

- **An issue with no known cause is a fair issue.** Its result may then be a finding (the cause, shown) and a proposal, with the fix left for a second run or for the maintainer.
- **A worker that finds the issue wrong** (it cannot be made to happen; "done when" cannot be met as written; the limits forbid the only fix) hands it back saying so. It does not quietly do something else.
- **"Done when" is what the result is held to.** The result's "How it was verified" answers it line by line.

## 6. The working guide

What is true of every issue belongs in the project, written once, and not in each issue. A project names its guide in `vesper.toml` (`guide`), and it must answer:

| Question | For example |
|---|---|
| How is the project built and run? | The commands; what must be in place first; how long they take |
| How is a change verified? | The kinds of test there are and which question each answers |
| Where does a run leave its results, and how are they read? | The output folder; the report's lines; which log holds what; how to tell a new error from a known one |
| What is there for diagnosis? | Tools for looking inside; how to add a check or a logged value; where past problems and their answers are written |
| What must be asked for or left alone? | Shared things, protected paths, steps only the maintainer may take |
| Where is what the project knows? | The index of its notes |

**What goes in the issue, and what in the guide.** The test is whether it is true of this issue only.

| In the issue | In the guide, and linked from the issue |
|---|---|
| The exact command for this issue, with its options, ready to run | What the command is, what each option does, what it needs in place, how long it takes |
| Which line of the result shows this problem, and what a good and a bad value look like here | Where results are left, what every line means, which log holds what |
| The files and tools that bear on this problem | How each tool is used |
| The link to the guide's section for each of these, by its heading | The sections themselves |

So an issue can be acted on from its own text by someone who knows the project, and by anyone else after reading the sections it links. A how-to is never copied into an issue: a copy in a hundred issues goes stale in a hundred places. If an issue needs a how-to the guide lacks, the guide is extended first and the issue links to it. A link names a section, not only a document; `vesper doctor` reports a link that leads nowhere.

**How the work is done is the project's to say.** Vesper has no method of its own: a worker follows the rules and the guide as a session native to the project would, including any that tell it to build or change tests, to run again after each change, and to keep the guide current with what a run taught. A project that wants that behaviour writes it in its rules; one that wants its guide or its tests changed only by the maintainer lists them under `never-touching`.

A project that already has these documents names them; it need not write new ones. `vesper doctor` reports a project with no guide, and an issue form that lacks the headings of part 5.

## What is deliberately not in the contract

- **How the project tests, builds or deploys.** Only the commands' names and their answers.
- **The project's rules.** Vesper reads them from the documents the project names and follows them as written. Where a rule and this contract disagree, the project's rule wins.
- **Anything private.** A project's contents, its issues' text and its maintainer's details do not come into this repository; `vesper.toml` lives in the project.
