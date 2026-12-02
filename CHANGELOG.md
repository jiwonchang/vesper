# Release notes

What each release of Vesper contains, newest first, and above them what has been merged since the last one. How versions and releases work is in [docs/process.md](docs/process.md).

**Stage: pre-alpha.** Vesper is designed, and its first two steps are built: a dry run that says what a run would do, and a run started by hand that claims an issue, has a worker at it and hands it on. Nothing yet verifies, reviews or merges the work.

---

## Unreleased

- New: `vesper run --once`, a run started by hand. For each issue it takes it puts the claim on the issue, makes a worktree and a branch of its own, starts one worker there (Claude Code, the first harness with an adapter), pushes what the worker committed, opens a draft pull request, and writes the handoff. `--issue` keeps it to one issue. Every issue ends as handed on, with its verification owed: Vesper does not yet verify work itself ([#34](../../pull/34)).
- New: a worker reports as it works, and Vesper posts each report on the issue while the work goes on: a test and what it showed, a suspected cause, the cause, a change tried, the fix and how it was confirmed, a fault found elsewhere. A worker stopped part-way has so left what it learned. The worker also writes the description of its draft pull request: what was reported, the cause, the change, how it was confirmed and what was not tested ([#34](../../pull/34)).
- New: a maintainer may let a worker run any command in one project (`commands = "any"` for that project in their own settings), so that nothing keeps it from building and testing. The default stays the list; with any command, nothing holds a worker to the paths a project says never to touch ([#34](../../pull/34)).
- New: what a worker may do is a list. It edits in its own worktree and runs only the commands the project's and the maintainer's settings for the harness allow, with a few Vesper adds; pushing and every command that writes to the code host are always refused, as are the paths a project lists under `never`. What was refused is said in the handoff. On Windows a shell command is not held to the path rules: there is no sandbox there ([#34](../../pull/34)).
- New: what a worker wrote is looked over before it is posted, and a part that seems to hold an address, a home folder or a secret stays on the maintainer's computer. Each run leaves a record there: what was decided, the task as given, the worker's answer and what it cost ([#34](../../pull/34)).
- New: `vesper run --dry`, the runner's first step. It reads the three layers of settings and a project's `vesper.toml`, refusing a file with anything wrong in it; looks at the project's ready issues; and says which it would take and in what order, which it would leave and why, and what would follow for each. It changes nothing. Python 3.11 or later, and nothing else to install ([#31](../../pull/31)).
- Changed: the settings and the contract are written in TOML, so that Vesper depends on nothing: a project's file is `vesper.toml`, and the settings Vesper ships with are `vesper/config/defaults.toml`. A `vesper.yml` must be written again; the contract's number is still 1, since nothing ever read the earlier form ([#31](../../pull/31)).
- Changed: no tiers of model and no helpers of Vesper's. One worker does each issue on the model named in `roles.lead`, and how it uses subagents is left to its harness; `roles.lead.steps-up-to` may name the model that leads the next attempt at an issue the lead could not finish. A worker and a reviewer are both started inside the project and named its rules and guide. Vesper is not to be a harness itself (`docs/design.md`, section 5) ([#31](../../pull/31)).
- Changed: the contract says exactly which headings make an issue's parts and what counts as an answer, which labels a project must give, that a handoff lets go of a claim, and that a comment is Vesper's only if the account Vesper acts under wrote it ([#31](../../pull/31)).
- The design: what Vesper is, how a run goes, how work is carried from one run to the next, and that the maintainer comes first (`README.md`, `docs/design.md`).
- The contract between Vesper and a project: `vesper.toml`, the signals each gives the other, and what is written on an issue (`docs/project-contract.md`).
- Any model and any harness: which harness and model lead the work, and which review it, are the maintainer's choice.
- Settings in three layers: what Vesper ships with (`vesper/config/defaults.toml`), a maintainer's own, never shared (`vesper/config/settings.example.toml` to start from), and a project's.
- A check at every commit that nothing personal, private or secret goes in (`tools/check-private.ps1`).
- The MIT licence. Vesper is to be written in Python.
- One worker for each issue, a strong model started inside the project; nobody labels an issue with its difficulty. The runner (time, claims, the stop, verification) stays plain code (`docs/design.md`, sections 1 and 5).
- Vesper has no way of working of its own: a worker follows the project's rules and guide as a native session would, including rules about building tests and keeping the guide current (`docs/design.md`, section 7).
- Decided for now: Vesper acts under the maintainer's own sign-in and keeps no account or token; how it works in a repository; a worker may read beyond the guide, within what the project lists (`docs/design.md`, section 7).
- The contract says what an issue must hold before Vesper takes it (what is wrong, how to see it, what is known, where to begin, done when, limits), and what working guide a project keeps (`docs/project-contract.md`, parts 5 and 6).
- Sending mail: a report or an alert to any addresses, from an account of the maintainer's own (`tools/send-mail.ps1`, `docs/mail.md`). Tested against a stand-in server only.
- How Vesper itself is developed, versioned and released, and what version 1.0.0 will mean (`docs/process.md`).
- How Vesper's work is measured: on every piece of work, by what becomes of it afterwards, and by public benchmarks and seeded faults before a release (`docs/process.md`, section 5).

---

No release has been made yet.
