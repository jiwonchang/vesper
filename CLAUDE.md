# Vesper

An agent that works through a repository's backlog while its maintainer is away. The design is `README.md` and `docs/design.md`; how Vesper and a project understand each other is `docs/project-contract.md`; how Vesper itself is developed and released is `docs/process.md` (read it before opening a pull request or releasing). This repository is **public**, and Vesper is **general**: it must work for any project.

Keep this file short. Detail belongs in the documents it points to.

## Hard rules

1. **Nothing personal, private or secret is ever committed or pushed**: no email address, name, home-folder path, telephone number or account detail of anyone; no key, token or password; nothing private from any project Vesper works on (its code, its notes, its issues' contents). Files, commit messages, branch names, issues and pull requests alike.
2. **Every commit is checked first.** The hooks in `.githooks` run `tools/check-private.ps1`; turn them on once in each clone with `git config core.hooksPath .githooks`. Where they are not on, run the check by hand. Never commit with `--no-verify`. Before a push: `pwsh -NoProfile -File tools/check-private.ps1 -Range origin/main..HEAD`.
3. **Commits are signed with a no-reply address**: `git config user.email <id>+<login>@users.noreply.github.com` in each clone. The check fails otherwise.
4. **If something private has been pushed, stop and tell the maintainer at once.** It stays in the history; deleting the file is not enough.
5. **Merge, delete a branch, or release only when the maintainer says to.** One standing permission: a worktree and its branch are cleared away once their work is merged and nothing is left in them.
6. **Other sessions may be working here.** Unless this folder is on a clean, current `main`, leave it untouched and work in a git worktree of your own. Commit only the files you changed, by name; never "add everything".
7. **Nothing particular to one project goes into Vesper.** No project's name, tools, labels or rules in the code or the documents; what differs between projects goes in the contract and in that project's own `vesper.toml`. A person's settings (an address for reports, mail settings, paths) go in files this repository ignores.

## How work is done

- One item of work, one branch, one pull request. Retarget a stacked pull request to `main` before its base branch is deleted.
- Verify a change by running it before calling it done; `python -m unittest` must pass. No dependency is added without the maintainer's word (`docs/design.md`, section 6). Say what was tested and what was not; a result reasoned out and not measured is said to be so.
- Vesper's work is measured (`docs/process.md`, section 5). Anything that does, reviews or reports work must record those measures; a number is never quoted without what it was measured on.
- When a problem is solved in a way that was not obvious, record the approaches weighed and the one taken, in the same change.
- Every pull request adds a line under "Unreleased" in `CHANGELOG.md`. A release is made only when the maintainer says to. Versions, stages and releases follow `docs/process.md`.
- A change to the contract changes what every project must write: say so in the pull request, and raise the contract's number when an existing `vesper.toml` would stop working.
- Write for a stranger. "The maintainer" is the person a repository belongs to; describe any project Vesper works on only in general terms.
