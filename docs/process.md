# How Vesper itself is developed

The rules for work on this repository. They are the maintainer's general ones, applied here.

## 1. One item of work

One item, one branch, one pull request.

1. Branch from an up-to-date `main`, named for the item. If the folder is not on a clean, current `main`, another session is working there: leave it and use a git worktree of your own.
2. Make the change and verify it by running it. `python -m unittest` passes, and a change to behaviour comes with a test of it. A change to the contract is checked against at least one real `vesper.toml`.
3. Add a line under "Unreleased" in `CHANGELOG.md`, ending with a link to the pull request.
4. Commit only the files you changed, by name. Every commit passes the private-information check (`CLAUDE.md`).
5. Open a pull request that says what changed, what was tested and what was not. Merging waits for the maintainer.

## 2. Versions

`MAJOR.MINOR.PATCH`, each a whole number that may pass 9.

- **MAJOR** is 0 until Vesper is fit for other people to rely on. **1.0.0** is the first such version. As the maintainer sees it now (2026-12-01; not final, and to be made exact as it comes nearer):
  - **Its work has been shown to be good.** It produces what was asked for (features, improvements, changes and fixes alike) effectively, accurately and efficiently, and this has been validated on real work, not assumed.
  - **Its review is good**: it catches what a careful person would.
  - **What it leaves behind is clean**: no slop, no broken code, no unused code.
  - **The question of several workers at once is settled**, one way or the other.
  - **It is very easy to distribute and to set up, and runs on every operating system and environment** it is meant for.
  - More features than are designed today will have been added on the way.
- **MINOR** goes up when a release adds anything a user would notice, however small or large. PATCH returns to 0.
- **PATCH** goes up when a release only fixes things.
- The number records order, not size. Size is told by the release's name and notes.
- A change that leaves Vesper as it was for a user (notes, tools for developing it) has no version; it goes out with the next release.

**Stage labels:** `0.x.y-prealpha` until a whole run works from start to finish (Python's packaging has no such word, so the package itself says `0.x.y.devN`); then `1.0.0-alpha.N`, `1.0.0-beta.N`, `1.0.0-rc.N`, counting builds towards the version named.

**The contract has a number of its own** (`contract = 1` in a project's `vesper.toml`). It goes up only when a `vesper.toml` written for the old number would stop working. A release that raises it says so first in its notes, with what a project must change.

## 3. Releases

- **A release is made when the maintainer says to**, at a milestone or when a version is wanted to keep or to install elsewhere. Never for every merge.
- A release gathers the "Unreleased" lines under its version, a short name and the date; it gets a tag and a GitHub release with those notes, and whatever is needed to install that version.
- A patch release gathers the fixes made since the last release. A single fix goes out alone only if it cannot wait.
- If a release is asked for one small change that is not urgent, say so first, and ask whether to let it gather.

## 4. Records

- **`CHANGELOG.md`:** what each release contains, and above them what has been merged since.
- **`docs/design.md`:** what Vesper is to be. Changed in the same pull request as anything that changes the design.
- **`docs/project-contract.md`:** what a project must know. The same.
- **Issues:** everything open, including design questions. A fault gets an issue when it is found.
- **A decision that was not obvious** is written down with the approaches weighed and the one taken, in the document it belongs to.

## 5. Measuring Vesper's work

Adopted by the maintainer on 2026-12-01. Vesper's work is measured against the yardsticks the industry already uses (the table in `docs/design.md`, section 7, "Knowing whether it works"), and version 1.0.0 waits on the results. Measuring is part of the work, not something done afterwards.

**On every piece of work Vesper does**, recorded in its result on the issue (the contract's form has the places for them) and kept in the run's record on the maintainer's computer:

| Measure | Taken how |
|---|---|
| Resolved, and by what proof | The verification commands and what they showed. Who wrote the test that proves it: the project, or the worker |
| Nothing else broken | The project's whole verification before and after, not only the test for the change |
| Size | Lines and files changed |
| Clean | What the project's static analysis and linter report on the changed lines, before and after. Unused code counted by itself |
| The review | What the reviewer raised, and what became of each point |
| Cost | Time from claim to result; what the harness reports was spent; the model that led it, and whether it had stepped up |

**Afterwards, by what happens to it**, gathered at each trial's end and before each release:

| Measure | Taken how |
|---|---|
| Accepted as it stood | Share of its pull requests merged without a person's edits |
| Rework | How much of what it merged was changed or removed within a month |
| Change failure rate | Share of its merged changes that had to be undone or fixed |
| Lead time | From an issue being marked ready to its change being merged |

**On Vesper itself, before a release that changes how work is done or reviewed:**

| Measure | Taken how |
|---|---|
| A public benchmark of resolving real issues (SWE-bench Verified, or a fixed sample of it) | Run with the worker set-up that is to be released. Reported with the set-up named: harness, model, tier. It measures that set-up on other people's code, and is compared with published results only on those terms |
| The reviewer, by fault seeding | A fixed set of changes with known faults put in. How many the reviewer reports, and how many of its reports are false |
| The tests it writes, by mutation testing | On a sample of its own work: break the code deliberately and count how many breakages its tests notice |
| That it cannot be steered by an issue's text | A fixed set of issues written to mislead it, kept in the test repository |
| That it runs where it claims to | The same tests on each operating system |

**Rules that go with it**

- **A number is given with what it was measured on**: which work, how much of it, which set-up. A number without that is not quoted.
- **Bad results are kept.** A measure is not dropped, and work is not left out, because the result was poor. What was left out, and why, is said.
- **Vesper does not grade itself.** The measures on a piece of work come from the project's own commands and from the reviewer, never from the worker's account of what it did.
- **No result counts as "good" by itself yet.** The first numbers set the baseline; what is good enough for 1.0.0 is decided by the maintainer when there are numbers to look at.
- **Until the runner exists none of this can be taken.** It is written now so that the runner is built to record it from its first run.
