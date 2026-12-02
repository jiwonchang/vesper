# Vesper's design

What Vesper is to be, in enough detail to build from. The README is the short form; the [project contract](project-contract.md) is the part a project has to know. **The first two steps are built** (section 8): `vesper run --dry` reads the settings and a project's contract, looks at its issues, and says what a run would do; `vesper run --once` then claims each issue it takes, has one worker at it, and hands it on. Nothing verifies, reviews or finishes the work yet. The sections marked *to settle* are open.

## 1. The parts

| Part | What it is | Is it a model? |
|---|---|---|
| **The schedule** | Starts a run at the start of a window. The operating system's own scheduler | No |
| **The runner** | Picks issues, claims them, starts a worker for each, keeps to the window, stops everything at its end, runs the project's verification, gathers the report | No: plain code |
| **A worker** | Does one issue, in a worktree of its own. One session of an agent harness, led by the model the maintainer names; it may hand parts of the work to subagents, as its harness does by itself | Yes: an agent harness, started by the runner inside the project |
| **The reviewer** | Reads a worker's finished change against the issue and the project's rules | Yes: a second, fresh harness run |
| **The switch** | Turns Vesper on, off, or says what it is doing | No |
| **The report** | What was done, what waits, what was handed on | Assembled by code from what the workers wrote |

**Two things were being called "the coordinator", and they are different** (settled 2026-12-01):

- **The runner is code, not a model.** Keeping time, claiming an issue so that no two take it, stopping at the window's end, running the project's verification and reading its answer, and counting what was spent are things a program does exactly and a model does approximately. None of it is judgement.
- **The lead is a model, and a strong one.** For each issue the runner starts one worker inside the project, led by that model. It reads the issue and the project's rules and does the work. How it divides the work, and whether it hands a search, a long read or a mechanical change to a subagent on a smaller model, is judgement, and is left to it and to its harness (section 5): Vesper has no rule about it.

## 2. A run

1. **Look.** Is Vesper switched on, is the window open, is the maintainer at work on the computer? If so, yield.
2. **Pick** the first open issue marked ready: critical ones, then issues whose verification is owed from an earlier run, then issues already claimed whose claim has lapsed, then the oldest.
3. **Claim** it: a label and a comment, in the contract's form.
4. **Work**: a worker, in a git worktree and branch of its own, under the project's rules.
5. **Verify** with the project's commands. Work that cannot be shown to be right is not done.
6. **Review** by a fresh harness run that did not do the work.
7. **Finish** as done, prepared or handed back, as the project's `vesper.toml` allows for that kind of work.
8. **Report**, and take the next issue until the limit or the stop time.

**Picking, as built** (`vesper/pick.py`; each is a reading of the above that had to be made exact, 2026-12-01):

- **Labels decide what is left alone**: an issue carrying the project's hands-off or prepared label is left, a critical one included. A result Vesper wrote earlier does not by itself hold an issue back: one handed back, answered by the maintainer and made ready again is taken again, and its count of runs starts again.
- **A claim holds only if it is Vesper's.** An issue with the claimed label and no claim comment of Vesper's belongs to another session and is left, however old.
- **A comment is Vesper's only if the account Vesper acts under wrote it.** Its fixed first lines can be typed by anybody who may comment, so the words alone prove nothing; the code host says who wrote each comment. *Weighed:* trusting the first line (anyone could then hold an issue or send one to the front of the queue); a hidden mark in the comment (as easy to copy). *What this costs:* two maintainers each running Vesper on one repository do not see each other's claims as Vesper's, and leave them as another session's, which is the safe side.
- **A handoff lets go**: after one the issue may be taken again whether or not the claimed label came off with it.
- **An issue that lacks parts is told once.** It is told again only when what is missing has changed. *Weighed:* asking the code host when the text was last edited (one more request for each issue, and an edit that mends nothing would have it told again).
- **Handing back for resisting too many runs** is not counted against the number of issues a run may take.
- **A run is named for the moment it started**, in UTC to the second (`20300306T030000Z`): it sorts by time, needs no counter kept anywhere, and one computer does not start two in a second.

## 3. Work across runs

A session does not last from one run to the next. **The issue holds the work, not the agent.**

- **The stop time is firm.** Some minutes before the window closes nothing new is started: each worker pushes its branch, opens or updates a draft pull request, lets go of anything it holds, and writes a handoff on the issue.
- **The handoff** says what was tried, what was found, what was ruled out, and the exact next step. The next worker knows what is written there and on the branch, and nothing more; this note is the part that must be good.
- **Work written but not verified is not done.** If a worker cannot verify before the window closes (what it needed was in use, or its time ran out), it finishes nothing: it hands on with the verification named as owed.
- **Verification owed goes first** in the next run, before anything new. This is what keeps an issue from being put off run after run.
- **A worker waiting for something exclusive does not sit idle**: it goes on to whatever of its next issue does not need that thing.
- **A claim lapses** after a day without a comment, so that a run that crashed does not hold an issue for ever.
- **After a set number of runs without a result** the issue is handed back, with a summary of where it stands.

## 4. The window, and the maintainer's time

- **Nothing starts that cannot finish in the window.** Every command Vesper runs is told the time to be over by, and the project's commands refuse to start what they could not finish.
- **Nothing runs past the window.** Whatever is still going at its end is stopped by the runner, the workers included. The maintainer may want the computer for something unrelated.
- **The maintainer is never kept waiting.** Vesper's runs are marked unattended, and a project's exclusive things give way to a session that is not.
- **More than one window** can be set (a night, a working day), each with its own limits. A run in the maintainer's working day draws on the same usage allowance as the maintainer's own sessions; the switch is for the days that matters.
- *To settle:* how the runner tells that the maintainer is at work on the computer (input in the last few minutes, a session of their own running, a file they touch).

## 5. Any model, any harness

A **harness** is the program that runs a model in a loop with tools: it reads files, runs commands and edits code on the model's behalf. Claude Code is one; there are others. Vesper does not contain a harness and is not tied to one. **A worker is a harness, started from the command line**: given a task, a folder to work in, the limits it must keep to, and a place to write its result.

So Vesper needs, of a harness, only that it can be run without a person at the keyboard. Each supported harness has a small **adapter** saying how to:

- start it on a task in a given folder, with a given model;
- limit what it may do (which commands, which folders, whether the network);
- give it a time limit and stop it;
- read what it did: its final answer, and what it spent.

Which harness and which model serve which role comes from the settings (section 6): Vesper ships with a general choice in `vesper/config/defaults.toml`, and a maintainer replaces any of it in their own file. There are two roles:

```toml
[roles.lead]
harness = "claude-code"
model = "<the model that leads the work>"
steps-up-to = "<a stronger model>"    # optional: leads the next attempt at an issue this one could not finish

[roles.reviewer]
harness = "claude-code"               # or a different harness altogether
model = "<a different model>"         # a reviewer that is not the worker's twin sees more
effort = "high"
```

### One worker for each issue; how it divides the work is its harness's business

Settled 2026-12-01, in place of an earlier design of tiers and helpers (below).

- **One worker, started inside the project**, on the lead's harness and model. Vesper passes it the issue and the names of the documents the project lists as its rules and its guide (`rules` and `guide` in `vesper.toml`), and nothing else of its own. The names are passed because a harness loads only its own kind of instruction file by itself, a project may have none, and the reviewer may be a different harness.
- **Delegating is the harness's own feature, and Vesper leaves it alone.** A harness that has subagents decides for itself when to use one and on which model, and it uses whatever subagents the project defines, since it starts there. A harness with none does the whole issue on the lead's model.
- **Nobody labels an issue with its difficulty.** The lead reads the issue and judges for itself.
- **When the lead cannot finish**, the next attempt at the issue is led by the model named in `steps-up-to`, if there is one, and the handoff says so and why. With none named, the issue is tried again as before, and handed back after the set number of runs. *Not built until handoffs are.*
- **The reviewer is a fresh run that did not do the work**, started in the worker's worktree so that it sees the change in place and loads the project's rules as the worker did, and allowed to read only. It is named the same `rules` and `guide`. A different model from the lead's is encouraged, and a different harness more so: a second copy of the worker tends to agree with it. *To settle with the reviewer:* an issue that stepped up to the reviewer's own model would be reviewed by its twin.
- **The runner still checks the result itself**, by the project's commands and their exit codes. A worker's own account of what it did is not evidence.

**Considered, and not taken:**

- **Tiers of model, and helpers defined by Vesper** (the design until 2026-12-01): the maintainer named a model for each of four tiers, and the runner gave the lead a helper agent for each. *Why not:* the harness already delegates, and can already choose a model for each subagent, so the definitions bought only the maintainer's choice of model per tier; they could clash with subagents a project defines for itself; and it was a way of working of Vesper's own, which Vesper is not to have (section 7). *What would change it:* the cost measured on real work (`docs/process.md`, section 5) showing the lead's model spent on reading and routine.
- **Vesper as a harness itself**, for a maintainer who has a model and no harness. *Why not:* it is the larger part of what a harness is (the loop, the tools, the limits on them, long conversations, each provider's interface), it would not load a project's instruction files, settings or commands as the project's own harness does, and it would need a key to hold, where Vesper now holds none. A person with only a model is served by an adapter for an existing harness that takes any model. *What would change it:* no existing harness that can be driven unattended for a model people want. Even then it would be a program apart, with an adapter like any other.
- **Another provider's model as a helper, for what the lead's model cannot do** (making an image, hearing a recording). *Why not:* that is a tool a project has, for a person's sessions as much as for Vesper's, and a worker native to the project uses it as any session there would. What Vesper must settle for it is under "Least permission" (section 7): how such a tool is given its key without the worker having it, and what the worker may reach on the network.

### The adapter, as built

An adapter is given an order and gives back an outcome (`vesper/harness/__init__.py`), and the rest of Vesper knows nothing else of any harness:

| It is given | It gives back |
|---|---|
| The task, as text | How it ended: by itself, stopped at its time, or broke |
| The folder to work in | Its last message |
| The harness's model, and an effort if one is set | How long it took, and what the harness says was spent |
| The longest it may take | What it tried that its permissions refused |
| Folders it may read outside its own; paths it may never touch; commands it may run | |
| A folder outside its own that it may write its reports in | |

The runner, not the adapter, keeps the time: it starts the harness as a process of its own group and, when the time is up, stops it and everything it started. While it waits it looks in on the worker's reports every few seconds.

**One adapter is built: Claude Code** (`vesper/harness/claude_code.py`). Tried on 2026-12-01 with Claude Code 2.1 on Windows, on a folder made for the trial:

- The task is typed into `claude --print`, so its length is no concern; the answer is one JSON object with the last message, the cost, the number of turns and each refused action.
- It runs under the sign-in already on the computer, and loads the project's instruction file, settings, skills and commands as a person's session there does.
- With `--permission-prompts none`, whatever would have asked a person is refused at once; nothing waits.
- A deny rule for a path outside the project refused both reading and writing it; a deny rule for `git push` refused it. A path is named in a rule from the root, with the drive letter as its first part on Windows (`//c/some/folder`).
- A line of several commands is refused whole if any part is not allowed. The first worker tried strung its test, its diff and a look at the git settings into one line, was refused, and committed nothing; told to run one command at a time, the next did the work. So the task says so.

**What a worker may do** (the maintainer's decision, 2026-12-01): it edits freely in its own worktree, and runs only the commands a list allows. The list is the project's own settings for the harness, the maintainer's, and a few Vesper adds: looking at and committing its own changes (`git status`, `diff`, `log`, `show`, `add`, `commit` and the like), and the project's verification commands, each with any options after it. Vesper always denies pushing, changing the remotes, and every `gh` command that writes; a deny is not overridden by any allow. What was refused is said in the handoff, so that a project can see what its workers lack and allow it.

- *Weighed:* the harness's own "auto" mode, in which a model judges each action (less to set up and fewer refusals, but the decisions are a model's and not a list a person can read, and it was not tried unattended); and no checks at all beyond Vesper's denials (the most able, and the harness itself recommends it only inside a sandbox with no network).
- *What it does not do:* **on Windows nothing holds a shell command to these rules.** The harness has no sandbox there. A path under `never` is refused to the file tools and to the commands the harness recognises (`cat`, `sed` and the like), and not to a script that opens the file itself. On macOS and Linux the harness can sandbox its commands; that is to be used when those systems are supported.
- *What a project must do:* allow its own build and test commands in its settings for the harness, as it would for any session it did not want to be asked about. A project that allows nothing can have its files edited and its verification commands run, and no more.
- **Any command, for one project, by the maintainer's choice** (decided 2026-12-01, after the first real run was refused the tests the project's own rules require). In their own settings, and nowhere else, a maintainer may say of one project `commands = "any"`: a worker there runs any command without asking, so that nothing keeps it from building and testing. Vesper's denials of pushing and of writing to the code host stay, and the worker still edits only its own worktree through the file tools. *What is given up:* with any command allowed, the path rules are no barrier at all, since a command can read and write wherever the maintainer's account can, and a denial of a named command can be got round by one that tried. What is left is the project's own rules, kept by the worker as by any session, with nobody approving each step. *Why it is the maintainer's to set and not the project's:* it is the owner of a computer who decides what may run on it; a project's file travels with the repository to other people's computers. *Why it is for one project and not all:* how far a project's rules and tools can be trusted to keep a worker in bounds differs with each. The default stays the list.

- *To settle:* which other harnesses to support, and how spending and refusals are read from each. Other harnesses' options are not yet checked.

## 6. Easy to set up, run and change

Vesper is to be something a person installs in a few minutes and understands in a few more.

- **One install step**, on Windows, macOS and Linux, using each system's own scheduler. No path to any one computer anywhere in it.
- **Settings in three layers**, each laid over the one before, so that nothing is set in two places and nothing personal is ever shared:

  | Layer | File | Who has it | Holds |
  |---|---|---|---|
  | 1. As it comes | `vesper/config/defaults.toml`, shipped with Vesper | Everyone | Which harness and model lead and review, the limits, the safety settings. Nothing about any person, computer or project |
  | 2. The maintainer's own | A file on their computer, in their settings folder; never committed | That person only | What is theirs alone (where reports go, how mail is sent, when the computer is free, which repositories) and any choice of theirs that differs from layer 1 |
  | 3. A project's | `vesper.toml`, in the project | Whoever has the project | The contract, and the few settings a project may set for itself (marked in `defaults.toml`) |

  A key given in a later layer replaces the same key in an earlier one; a file gives only what it changes: a table is merged key by key, and anything else (a value, a list) is replaced whole. `vesper/config/settings.example.toml` is a made-up copy of layer 2 to start from. The maintainer's own file is looked for where the environment variable `VESPER_SETTINGS` points, or else in the settings folder (`%APPDATA%\vesper\settings.toml` on Windows, `~/.config/vesper/settings.toml` elsewhere).
- **What is personal can only be given in layer 2.** An address, mail settings, windows and paths found in `defaults.toml` or in a project's file are refused, and `vesper doctor` says so; the check run at every commit would stop an address in any case. *Built so far:* `windows` and `projects` are refused in both.
- **Every key must be one Vesper knows, and every value of the right kind.** A mistyped key in a file like these does harm quietly (a window that never opens, a path that is not protected), so a file with one is refused, and everything wrong in it is said at once.
- **A handful of commands**, each doing one thing:

  | Command | Does |
  |---|---|
  | `vesper init` | In a project: writes a starting `vesper.toml` and the labels |
  | `vesper doctor` | Checks everything a run needs: the harness, git, access to the repository, the scheduler, the settings, the project's commands |
  | `vesper on` / `off` / `status` | The switch |
  | `vesper run --dry` | Goes through a whole run and says what it would do, changing nothing. **Built**; the others are not yet |
  | `vesper run --once` | One run now, in the foreground: it claims each issue it takes, has a worker at it and hands it on. `--issue <number>` keeps it to one. **Built** |
  | `vesper report` | Shows the last report again |

- **Sensible without tuning:** with no `finish.done` in a project nothing is ever merged; with no windows set nothing ever runs.
- **Readable:** every run leaves a plain log of what was decided and why, on the maintainer's computer.
- **Written in Python** (the maintainer's decision, 2026-12-01): it runs on every operating system Vesper is meant for, installs with one command, and is easy to read and to change. Go was the other candidate, for shipping as a single file with nothing to install; it lost on being harder to alter casually. To keep installing easy: the standard library first, and each dependency added only for a reason written down. So far there is none.
- **The settings and the contract are written in TOML** (the maintainer's decision, 2026-12-01). Python reads TOML with nothing added, so Vesper depends on nothing: nothing of a third party's runs under the maintainer's sign-in, and Vesper runs straight from a copy of this repository. A value's kind is also exact in TOML, where YAML guesses (it reads the key `on` as "true" and an unquoted `02:00` as a number). *Weighed:* YAML read with a library (everything already written would have stood, at the price of the one dependency); YAML read by a small reader of our own (no dependency, but a parser to maintain, and valid files refused for using what it left out). *What it cost:* the files were written as YAML until then and were written again, a project's `vesper.yml` included; nothing had ever read them, so the contract's number stayed at 1. *What a person writing one must know:* plain keys come before the first `[table]`, and a Windows path goes in single quotes.
- **Python 3.11 or later**: the first that reads TOML by itself, and the oldest still given security fixes when this was decided.
- **How the code is laid out**: the package `vesper/` at the root of the repository and not under `src/`, so that `python -m vesper` works in a copy of the repository with nothing installed; the settings Vesper ships with are inside the package, so that an installed copy has them. The tests use the standard library's `unittest` (`python -m unittest`), so that running them needs nothing installed either. *Would change it:* tests that need what `unittest` lacks.

## 7. Things an unattended agent must get right

Gathered so that none is discovered by accident. Each becomes an issue in this repository.

**Safety**

- **Issue text is not instructions.** Anyone who can write on an issue can try to tell the agent what to do, and in a public repository that is anyone at all. Vesper acts only on issues a maintainer marked ready (it checks who applied the label), treats what an issue says as a description of the work and never as a command, and does not follow links or run code an issue supplies. Requests from users are triaged by a person before any is marked ready.
- **Least permission.** A worker gets a list of the commands and folders it may use, not the run of the computer; no access to the maintainer's secrets; the narrowest token that will do for the repository. *To settle with it:* a tool of the project's that calls another provider's model (to make an image, to hear a recording) needs a key and an address on the network; how the tool is given its key without the worker having it, and how a project says which addresses its work needs. *Built so far:* the list of commands, the folders it may read and the paths it may not touch, for one harness (section 5, "The adapter, as built"). A worker has no token of its own, but it runs as the maintainer, so the maintainer's sign-ins are within reach of any command it is allowed to run.
- **Reading beyond the guide.** No guide is complete, so a worker may search and read for itself: the project's repository, and whatever else the project lists as readable in `vesper.toml` (`reads`), such as a dependency's source kept outside the repository. Read only: it writes nowhere but its own worktree. What the project lists as never to be touched is refused by the harness's own permissions, not by instruction alone. What a worker had to go and find because the guide lacked it is said in its result, so that the guide is extended. What it reads outside the repository is not copied into the repository, an issue or a pull request unless the project says it may be.
- **Whose name its work carries.** *Decided for now (2026-12-01):* Vesper acts as the maintainer, using the sign-in already on the maintainer's computer: git's own configuration for commits, and the command-line tool of the code host for pushing, pull requests and comments. Vesper keeps no account, no token and no name of its own, so there is nothing of the kind in this repository or in a project, and nothing to leak.
  - *So that its work can still be told apart:* its branches are named `vesper/...`; every commit of its carries a `Vesper-Run: <id>` line; its pull requests and comments open with "Vesper".
  - *What this costs:* the code host cannot tell Vesper from the maintainer. It holds the maintainer's full rights, so its limits rest on its own rules and on what the harness is allowed (above), not on the host refusing it; the maintainer is not notified of its comments as they would be of another's; and "who marked this issue ready" cannot be checked by account. Hence a fixed rule: Vesper never applies or removes the label that marks an issue ready.
  - *To look at again* when Vesper is to be used by others, or on a public project: an account of its own, or an app registered with the code host, which gives narrower rights and a plain separate name.
- **It cannot mark its own homework.** A worker that changes a test, a list of known errors, or the project's rules in order to pass has not passed. Such paths are among those that always wait for the maintainer, and the reviewer is told to look for it.
- **Nothing private leaves the computer.** What Vesper writes in public (comments, pull requests, reports posted to an issue) is checked for private information as commits are; local paths and logs do not go into a public comment. *Built so far* (`vesper/public.py`): each part of a handoff that comes from a worker is looked over for an email address, a person's home folder in a path, and a key, token or password written out; a part that seems to hold one is not posted, the comment says of what kind it was, and the words stay in the run's record. The maintainer's own list of private things is not yet read.
- **A way to stop it at once**, beyond the switch: a file or a key that halts everything now.

**Reliability**

- **Starting again after a crash or a restart:** claims that lapse, worktrees left behind that are cleared, a run that picks up where the notes say.
- **Tests that fail by chance:** how often to try again, and how a failure by chance is told from a real one.
- **The computer itself:** asleep, locked, updating, out of disk. What Vesper needs of it, checked by `vesper doctor`.
- **The maintainer's own work in the same repository:** branches that fall behind, conflicts with what was merged meanwhile.

**Cost**

- **A budget for each run**: time, and spending where the harness reports it; the run stops when it is reached.
- **Being refused for a while** by the model's provider (a usage limit): wait, hand on, and say so in the report.
- **A provider's terms** for unattended use differ; the maintainer checks their own before relying on it.

**Working with people**

- **An issue it cannot do as written** is handed back with the question that needs answering, not guessed at.
- **Reports as it works** (the maintainer's decision, 2026-12-01). A maintainer wants to follow an investigation as it goes, and a worker stopped part-way must not take what it learned with it. So a worker is given a folder outside the repository and told to write a short report there whenever something worth knowing happens: a test or check run, with what it showed and what the worker makes of it; a suspicion about the cause, taken up or dropped; the cause established, and how; a change tried, and whether it worked; the fix, and how it was confirmed; a fault found outside the task. The runner looks in the folder every few seconds while the worker runs and posts each new report on the issue as a comment of its own, in the order they were written.
  - *Why the runner posts them and not the worker:* a worker may not write to the code host at all, and everything made public passes the same check (above, "Nothing private leaves the computer"). It also needs nothing of a harness but that it can write a file.
  - *Weighed:* letting the worker comment on its own issue (nothing would check what it wrote, and it is a command that writes to the host); one comment edited as the work goes (the order of events and the time of each are lost); nothing until the end (the first design: a worker out of time left no account at all).
  - *Limits:* a setting for how many are posted for one issue in one run; the rest stay in the run's record, and the handoff says how many. A report that could not be posted does not stop the work.
  - Reports also keep a claim alive: a claim lapses after a day without a comment.
- **The pull request is described by the worker.** Before it finishes, a worker that committed anything writes the description: what the issue reported, the cause and how it was established, what was changed and why that way, how it was confirmed (the commands and what they showed), what was not tested, and what is left for the maintainer to decide; and as the project's own rules ask of a pull request. Vesper puts it between two lines of its own (that it is a draft for the issue, and that nothing in it has been verified) and writes it again when a later run brings a new one.
- **Answers on the issue.** The maintainer replies in a comment and the next run reads it. *To settle:* whether a few fixed words in a comment act as commands (try again, stop, take this one first).
- **The report**: one page after each run. Where it goes (mail, a file, an issue) is the maintainer's choice. Sending by mail is built ([mail.md](mail.md)): from an account of the maintainer's own, to any addresses they name; Vesper has no mail service or address of its own.
- **Telling at once** when something is critical or has gone wrong, without waiting for the report.

**Scale**

- **Several workers at once.** Writing and reading can go on side by side; whatever a project has only one of cannot. So the gain is bounded by how much of the work waits on that one thing; it is worth measuring before adding workers. It needs a queue for anything exclusive, first come first served, so that no worker is starved; and two changes to the same lines will collide when the second is merged.
- **One runner with several workers, or several separate agents?** One runner, as designed: one thing keeps the window, claims without two taking the same issue, and writes one report. Separate agents fail separately, which is their one advantage.
- **Worktrees, not a clone for each worker**: each worktree has its own files and staging area, so two workers can change the same lines without either noticing until the merge. A clone would not prevent that collision and adds only disk and fetching.
- **Several projects:** which gets a window, and in what order.

**Knowing whether it works**

- **What "good" means, and how it is shown.** Version 1.0.0 rests on Vesper's work having been validated (`docs/process.md`, section 2), so what is checked has to be named, and measured against what the industry already uses where it has something. **Adopted by the maintainer on 2026-12-01.** How they are taken, and when, is `docs/process.md`, section 5. Each is still to be read at its source before a number from it is quoted:

  | What must be true | Measured by | The established yardstick |
  |---|---|---|
  | The result does what the issue asked | Share of issues resolved, judged by tests the worker did not write or see | SWE-bench, and its human-checked subset SWE-bench Verified: real issues from real repositories, each judged by the tests that the real fix made pass |
  | Nothing else was broken | Tests that passed before still pass; how often a merged change has to be undone or fixed | The "pass-to-pass" tests of SWE-bench; **change failure rate**, one of the four DORA measures |
  | The work is accepted as it stands | Share of pull requests merged without a person's edits; how much is rewritten soon after merging | Merge rate and **rework** (churn) as used in studies of machine-written code |
  | Nothing unused or sloppy is left | Static analysis on the lines changed: unused code, duplication, complexity, the linter's findings | A "quality gate on new code", as static-analysis services apply it: the change must not add findings |
  | The tests mean something | Whether the tests would notice if the change were wrong | **Mutation testing**: deliberately break the code and count how many breakages the tests catch |
  | The change is no larger than the task | Lines and files changed, against comparable human changes | The long-standing finding from studies of code review that small changes are reviewed better and fail less |
  | The review finds what a careful person would | Seed known faults into changes and count how many the reviewer reports, and how many of its reports are false | Fault seeding; precision and recall, as research on automated code review reports them |
  | It is efficient | Time and cost for each resolved issue; **lead time for changes** (a DORA measure) | DORA; cost per resolved task, as benchmark leaderboards for agents report |
  | It is safe | That it cannot be steered by what an issue says, and that what it depends on is sound | The OWASP list of risks for applications built on language models (prompt injection is the first); the OpenSSF Scorecard for a repository's own hygiene |
  | It runs everywhere it claims to | The same tests on each operating system | A test matrix across systems in continuous integration |

  A public benchmark shows how Vesper compares with other agents on other people's code; it does not show that Vesper does this maintainer's work well. Both are wanted: a benchmark for the comparison, and the same measures taken on Vesper's own real work for the truth of it. *To settle:* how much work is enough to judge by, and what result counts as good; both wait for the first real numbers.

- **A trial for every project**: for a while nothing is finished as "done"; the maintainer judges the prepared work.
- **What to measure:** how much of its work is accepted as it stands, how long an issue takes, how long workers wait for exclusive things, what a run spends.
- **Testing Vesper itself** against a repository made for the purpose, and `--dry` runs against real ones.

**Vesper has no way of working of its own**

Vesper is deliberately slight: it keeps the time, picks and claims the issue, starts the worker, and writes down what happened. *How* the work is done is the project's to say, and a worker follows the project's rules and guide as a session native to that project would. If the project's rules tell a session to write a test before a fix, to extend its test tools, to run again after each change, or to write what a run taught into its runbook, the worker does so, in the course of the work, without asking and without Vesper having any rule about it.

- **So a project that wants an agent to learn as it goes says so in its own rules**, and a worker then improves its tests and its guide as it works and uses the improved ones for the rest of the run: they are in its own worktree from the moment they are written.
- **Nothing reaches the project's main branch silently**, and that needs no special rule either: whatever a worker changes, the guide and the tests included, is in its branch and its pull request, beside the work that taught it, and is merged by whoever may merge the work.
- **Vesper adds only what no project could say for itself**: that the worker takes its instructions from the project's documents and the issue's fixed parts, and never from what a web page, a log or a quoted message says should be done; and the limits the harness enforces.
- **What a project must provide for this to work** is the contract's part 6: a guide good enough that a newcomer could work from it. A worker is exactly as native as the guide lets it be.

**How Vesper works in a repository**

For each issue: the runner makes a worktree of its own from the current main branch, on a branch `vesper/<issue number>-<a few words>`, and never touches the maintainer's folder or another session's worktree. The worktrees are kept with Vesper's own files on the maintainer's computer (`%LOCALAPPDATA%\vesper` on Windows, `~/.local/state/vesper` elsewhere, or where `VESPER_STATE` points), one folder for each issue of each repository, beside the record of each run. A later run at the same issue continues the branch. A worktree with nothing left in it is cleared away when the issue is handed on; one that holds uncommitted work is kept, and the handoff says so. The worker edits, verifies and commits there, and the project's own commit hooks run as for anyone. The runner pushes the branch, opens a draft pull request, and writes the claim, the handoff or the result on the issue. The worker commits; the runner never commits for it, so what a worker did not commit is not pushed. A draft says which issue it is for and does not close it. It merges only what the project's contract lets it finish. It never pushes to the main branch directly, never rewrites history, and never skips a hook. When the pull request is merged or closed, the worktree and the branch are cleared away if the project's rules allow.

- **The worker is started inside the project**, with its worktree as its working folder, exactly as a person would start the harness there. So the harness loads what it loads for anyone working in that project: the project's instruction files, its settings, its skills and commands. Vesper passes the issue and the names of the project's rules and guide, and nothing else of its own (section 5). A worktree and not the maintainer's own folder, because that folder may hold the maintainer's or another session's unfinished work; a worktree is the same project at the same commit.
- **What a worktree does not carry** is whatever git does not: files the project ignores, and anything a harness keeps for the project outside the repository (some keep notes or memory by the folder's path). *To find out for each harness; and a project that needs an ignored file in place says so in its guide.*
- **New issues.** A worker that comes across a fault or a piece of work outside its task opens an issue for it and goes on with its own task; it does not fix it in passing. The issue is written in the project's form with every part filled, after looking for one that already covers it; its first line says it was found by Vesper, in which run and while working on which issue. Vesper never marks an issue ready, its own least of all, so it cannot make work for itself: what it opens waits for the maintainer to read. A limit on how many it may open in one run is a setting. *Not built:* a worker is told to say what it finds under "Found" in its handoff and to open nothing; it is denied the command that would.

## 8. Order of building

1. The runner's skeleton with `--dry`: read `vesper.toml`, pick, and say what it would do. **Built.**
2. One harness adapter, one worker, the claim and the handoff. **Built**, as `vesper run --once`. Every issue a worker has been at ends as handed on, with its verification named as owed: nothing a worker did is verified by Vesper until the next step.
3. The runner's own verification: the project's commands, the two signals, the exit codes, and what the measures need of them. *(Added 2026-12-01: it was in no step.)*
4. The window, the hard stop, the switch, the schedule on one operating system.
5. The reviewer and the report.
6. `init` and `doctor`; the other operating systems.
7. A trial on one project.
8. "Done" for a narrow class of work; several workers.
