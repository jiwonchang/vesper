# The contract between Vesper and a project

Vesper is general; a project is particular. This page is everything the two have to agree on, and it is deliberately small. Whatever is not here is the project's own business.

**Status: a design. Nothing reads `vesper.yml` yet.** It will change as the runner is built and first used; the version number at the top of the file says which form a project wrote for.

There are four parts.

## 1. The settings file: `vesper.yml`

At the root of the project's repository. It answers the questions Vesper cannot answer by itself.

```yaml
contract: 1

# The documents that are this project's rules. Vesper reads them before it does anything, as
# any session working in the project would.
rules:
  - CLAUDE.md
  - docs/process.md

# What the project calls each thing. The left side is fixed; the right side is the project's
# own label, so a project that already has labels keeps them.
labels:
  ready: agent-ok                # Vesper may take this issue
  hands-off: needs-maintainer    # needs a person's judgement or decision; Vesper leaves it
  live-check: needs-live-test    # must be verified in the real environment before it is done
  critical: critical             # taken first; the maintainer is told at once
  claimed: in-progress           # a session has it
  prepared: ready-for-review     # built, and waiting for the maintainer to look

# How to verify. Each is a command run from the repository's root.
verify:
  quick:                         # needs nothing shared; may run at any time
    run: npm test
    longest: 5m
  live:                          # needs something only one session may use at a time
    run: scripts/test-on-device.sh
    longest: 10m
    exclusive: true              # the project's own command does the taking of turns (part 2)
  everything:                    # the whole of the project's checks, to show nothing else broke
    run: npm run test:all
    longest: 20m
  clean:                         # static analysis and the linter; Vesper compares before and after
    run: npm run lint -- --format json
    longest: 5m

# How each kind of work may end. Nothing is "done" without the maintainer unless it is listed.
finish:
  done:                          # verified, reviewed and merged by Vesper
    - kind: fix
      needs: [quick, live]       # which verifications must pass
      largest-change: 200        # lines; beyond this it is prepared instead
      never-touching:            # paths that always wait for the maintainer
        - "src/billing/**"
        - "docs/rules/**"
  prepared:                      # everything else that is marked ready
    - kind: feature
    - kind: improvement
  trial: true                    # while true, nothing is "done": all of it is prepared

# How much, and when.
limits:
  issues-per-run: 3
  runs-before-handing-back: 3    # an issue that resists this many runs goes to hands-off

# Where the project keeps its record of changes, if work is to add a line to it.
changelog: CHANGELOG.md
```

A project need not write all of it. Without a `finish.done` section nothing is ever merged by Vesper; without `verify.live` there is nothing exclusive to take turns at.

## 2. What Vesper tells the project's commands

When Vesper runs any of the project's commands it sets two environment variables. A project's scripts may use them or ignore them.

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

Three comments have a fixed first line, so that the next run, a person, or another tool can find them.

**The claim**, when work starts:

```
**Vesper: claimed** at <time>, run <id>. Branch `<branch>`.
```

**The handoff**, when a run ends with the work unfinished:

```
**Vesper: handed on** at <time>, run <id>. Branch `<branch>`, pull request #<n> (draft).

Tried: ...
Found: ...
Ruled out: ...
Verification owed: <the exact command, or "none">
Next step: ...
```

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
Cost: <time from claim to result; spent; tier started at and finished at>
For the maintainer: <how to try it; what to decide> (prepared and handed back only)
```

The lines from "Nothing else broken" to "Cost" are Vesper's measures of its own work (its `docs/process.md`, section 5). They come from the project's commands and from the reviewer, not from the worker's own account. A project that has no static analysis says so in `vesper.yml`, and that line then reads "not measured here".

A claim with no later comment for a day has lapsed, and the issue may be taken again.

## What is deliberately not in the contract

- **How the project tests, builds or deploys.** Only the commands' names and their answers.
- **The project's rules.** Vesper reads them from the documents the project names and follows them as written. Where a rule and this contract disagree, the project's rule wins.
- **Anything private.** A project's contents, its issues' text and its maintainer's details do not come into this repository; `vesper.yml` lives in the project.
