"""The adapter for Claude Code, run without a person at the keyboard.

Checked on 2026-12-01 against Claude Code 2.1 on Windows (what was tried is in docs/design.md,
section 5): the task is typed into `claude --print`; the answer comes as one JSON object with
the last message, the cost and whatever was refused; a refused action is refused, not waited on.

What a worker may do (the maintainer's decision, 2026-12-01): edit freely inside its own folder,
and run only the commands that are allowed by a list: the project's own Claude Code settings,
the maintainer's, and the few Vesper adds here. Anything else is refused and reported.
"""

import json
import shutil
import tempfile
from pathlib import Path

from vesper import VesperError
from vesper.harness import BROKE, ENDED, OUT_OF_TIME, Adapter, Order, Outcome

# What every worker needs to do its work as the task asks: look at and commit its own changes.
ALWAYS_ALLOWED = tuple(f"Bash(git {verb}{rest})" for verb in (
    "status", "diff", "log", "show", "add", "commit", "rev-parse", "ls-files", "grep", "blame", "branch --show-current",
) for rest in ("", " *"))

# What is Vesper's to do, or nobody's, and never a worker's. A deny cannot be overridden by
# any allow, in the project's settings or anywhere else.
NEVER_ALLOWED = tuple(f"Bash({command}{rest})" for command in (
    "git push", "git remote", "gh pr create", "gh pr merge", "gh pr edit", "gh pr comment", "gh pr close",
    "gh pr ready", "gh pr review", "gh issue create", "gh issue edit", "gh issue comment", "gh issue close",
    "gh issue reopen", "gh issue delete", "gh label", "gh release", "gh repo", "gh api", "gh secret",
    "gh auth", "gh workflow", "gh run rerun",
) for rest in ("", " *"))


def rule_path(path: str) -> str:
    """A path as a permission rule names it: from the root, with forward slashes, and on
    Windows the drive letter as its first part (//c/some/folder)."""
    full = Path(path).expanduser().resolve().as_posix()
    if len(full) > 1 and full[1] == ":":
        return "//" + full[0].lower() + full[2:]
    return "/" + full


def permissions(order: Order) -> dict:
    allow = list(ALWAYS_ALLOWED) + [f"Bash({command}{rest})" for command in order.may_run for rest in ("", " *")]
    if order.any_command:
        allow.append("Bash")        # every command, without asking. The denials below still stand.
    deny = list(NEVER_ALLOWED)
    for folder in order.reads:
        allow.append(f"Read({rule_path(folder)}/**)")
        deny.append(f"Edit({rule_path(folder)}/**)")
    if order.notes:
        allow += [f"Read({rule_path(str(order.notes))}/**)", f"Edit({rule_path(str(order.notes))}/**)"]
    for path in order.never:
        for tool in ("Read", "Edit"):
            deny += [f"{tool}({rule_path(path)})", f"{tool}({rule_path(path)}/**)"]
    return {"allow": allow, "deny": deny}


class ClaudeCode(Adapter):
    name = "claude-code"

    def __init__(self, program: str | None = None, settings_folder: Path | None = None):
        self.program = program
        self.settings_folder = settings_folder

    def command(self, order: Order) -> tuple[list[str], str | None]:
        program = self.program or shutil.which("claude")
        if not program:
            raise VesperError("The `claude` command was not found. Install Claude Code and sign in to it, "
                              "or name another harness in your settings.")
        folder = self.settings_folder or Path(tempfile.mkdtemp(prefix="vesper-"))
        folder.mkdir(parents=True, exist_ok=True)
        settings = folder / "claude-code-settings.json"
        settings.write_text(json.dumps({"permissions": permissions(order)}, indent=1), encoding="utf-8")
        argv = [program, "--print", "--output-format", "json",
                "--permission-mode", "acceptEdits",      # edits inside its own folder need no asking
                "--permission-prompts", "none",          # nobody can answer: what would ask is refused
                "--settings", str(settings),
                "--model", order.engine.model]
        if order.engine.effort:
            argv += ["--effort", order.engine.effort]
        return argv, order.task

    def read(self, how: str, seconds: float, code: int | None, out: str, err: str) -> Outcome:
        if how == OUT_OF_TIME:
            return Outcome(OUT_OF_TIME, "", seconds, raw=out)
        try:
            answer = json.loads(out)
            if not isinstance(answer, dict):
                raise ValueError
        except ValueError:
            said = (err or out or "").strip()[-2000:] or f"it ended with code {code} and said nothing"
            return Outcome(BROKE, "", seconds, said=said, raw=out)
        refused = tuple(_refusal(denial) for denial in answer.get("permission_denials") or [])
        spent = answer.get("total_cost_usd")
        turns = answer.get("num_turns")
        if answer.get("is_error") or answer.get("subtype") != "success":
            said = "; ".join(str(error) for error in answer.get("errors") or []) or str(answer.get("subtype"))
            return Outcome(BROKE, str(answer.get("result") or ""), seconds, spent, turns, refused, said, out)
        return Outcome(ENDED, str(answer.get("result") or ""), seconds, spent, turns, refused, raw=out)


def _refusal(denial: dict) -> str:
    given = denial.get("tool_input") or {}
    what = given.get("command") or given.get("file_path") or given.get("path") or ""
    return f"{denial.get('tool_name', 'a tool')}: {what}".strip(": ")[:200]
