# How Vesper itself is developed

The rules for work on this repository. They are the maintainer's general ones, applied here.

## 1. One item of work

One item, one branch, one pull request.

1. Branch from an up-to-date `main`, named for the item. If the folder is not on a clean, current `main`, another session is working there: leave it and use a git worktree of your own.
2. Make the change and verify it by running it. A change to the contract is checked against at least one real `vesper.yml`.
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

**Stage labels:** `0.x.y-prealpha` until a whole run works from start to finish; then `1.0.0-alpha.N`, `1.0.0-beta.N`, `1.0.0-rc.N`, counting builds towards the version named.

**The contract has a number of its own** (`contract: 1` in a project's `vesper.yml`). It goes up only when a `vesper.yml` written for the old number would stop working. A release that raises it says so first in its notes, with what a project must change.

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
