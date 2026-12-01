# Vesper

An agent that works through a repository's issues while its owner is away. The design is `README.md`. This repository is **public**.

## Hard rules

1. **Nothing personal, private or secret is ever committed or pushed** (owner's instruction, 2026-12-01): no email address, name, home-folder path, telephone number or account detail of the owner or of anyone; no key, token or password; nothing private from any project Vesper works on (its code, its notes, its issues' contents). This covers files, commit messages, branch names, and the text of issues and pull requests.
2. **Every commit is checked first.** The hooks in `.githooks` run `tools/check-private.ps1` on what is staged and on the message; turn them on once in each clone with `git config core.hooksPath .githooks`. If the hooks are not on, run the check by hand. Never commit with `--no-verify`. Before a push, run it over what is to be pushed: `pwsh -NoProfile -File tools/check-private.ps1 -Range origin/main..HEAD`.
3. **Commits are signed with a no-reply address**, never a real one: `git config user.email <id>+<login>@users.noreply.github.com` in each clone. The check fails otherwise.
4. **A person's settings stay on their computer:** an address for reports, mail settings, paths. They go in files this repository ignores (`.local/`, `*.local.json`), never in a tracked file, an example or a test.
5. **If something private has been pushed, stop and tell the owner at once.** Deleting the file is not enough: it stays in the history, and a public repository may already have been copied.
6. **Merge, delete a branch, or release only when the owner says to.**

## How work is done

- One item of work, one branch, one pull request. If this folder is not on a clean, current `main`, another session is working here: leave it and work in a git worktree of your own. Commit only the files you changed, by name.
- Write for a stranger: this is read by people who know nothing of the owner or the owner's projects. Describe a project Vesper works on only in general terms.
- Say what was tested and what was not.
