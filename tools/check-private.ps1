<#
.SYNOPSIS
  Looks for personal, private or secret information in what is about to be committed.
  Exit code 1 if anything is found; nothing is changed.

.DESCRIPTION
  Run by the pre-commit and commit-msg hooks in .githooks (turn them on once in each clone:
  git config core.hooksPath .githooks), and by hand before a push. It reads only the lines a
  change adds, so what a repository already holds is not reported again.

  What it looks for:
    - email addresses (GitHub's and Anthropic's no-reply addresses and example.com are allowed)
    - a person's home folder in a path (C:\Users\<name>\, /Users/<name>/, /home/<name>/)
    - keys, tokens and passwords written out
    - files that hold such things (.env, *.pem, *.key, *.local.json)
    - anything matching a line of the owner's own list, which is kept on the owner's computer
      and never in a repository:  ~/.claude/private-patterns.txt  (one regular expression a line)

  A line that must stay (an address in an example, say) can be let through by ending it with
  the words  private-check: allow  . Say why in the commit message.

.PARAMETER Range
  Check the commits in a range (for example origin/main..HEAD) instead of what is staged.

.PARAMETER MessageFile
  Check a commit message file (the commit-msg hook passes it).

.PARAMETER RequirePrivateAuthor
  Also fail if commits would be signed with an address that is not a no-reply one. For a
  public repository.
#>
param(
    [string]$Range = '',
    [string]$MessageFile = '',
    [switch]$RequirePrivateAuthor
)
$ErrorActionPreference = 'Stop'

$allowedMail = '(@users\.noreply\.github\.com|^noreply@anthropic\.com|@example\.(com|org|net)|^git@github\.com)$'
$rules = @(
    @{ Why = 'an email address'; Find = '[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}'; Unless = $allowedMail },
    @{ Why = "a person's home folder in a path"; Find = '(?i)([A-Z]:\\+Users\\+(?!Public\b|Default\b|<)[^\\\s"''`<>]+|/(Users|home)/(?!<)[A-Za-z0-9._-]+/)' },
    @{ Why = 'a private key'; Find = '-----BEGIN [A-Z ]*PRIVATE KEY' },
    @{ Why = 'an access token'; Find = '\b(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|gho_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})' },
    @{ Why = 'a password, secret or key written out'; Find = '(?i)\b(password|passwd|pwd|secret|api[_-]?key|token|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*["''][^"''\s]{6,}["'']' }
)
$ownList = Join-Path $HOME '.claude\private-patterns.txt'
if (Test-Path $ownList) {
    foreach ($line in Get-Content $ownList) {
        if ($line.Trim() -and -not $line.StartsWith('#')) { $rules += @{ Why = "something on the owner's own list"; Find = $line.Trim() } }
    }
}

function Hide([string]$text) {
    # Enough to find it, not enough to give it away.
    if ($text.Length -le 6) { return '*' * $text.Length }
    $text.Substring(0, 2) + ('*' * [Math]::Min(12, $text.Length - 4)) + $text.Substring($text.Length - 2)
}

$found = @()
function Test-Line([string]$where, [string]$line) {
    if ($line -match 'private-check:\s*allow') { return }
    foreach ($rule in $script:rules) {
        foreach ($match in [regex]::Matches($line, $rule.Find)) {
            if ($rule.Unless -and $match.Value -match $rule.Unless) { continue }
            $script:found += "${where}: $($rule.Why): $(Hide $match.Value)"
        }
    }
}

if ($MessageFile) {
    $n = 0
    foreach ($line in Get-Content $MessageFile) { $n++; if (-not $line.StartsWith('#')) { Test-Line "commit message, line $n" $line } }
}
else {
    $diff = if ($Range) { git diff -U0 --no-color $Range } else { git diff --cached -U0 --no-color }
    $file = ''; $at = 0
    foreach ($line in $diff) {
        if ($line -match '^\+\+\+ b/(.*)$') { $file = $Matches[1]; continue }
        if ($line -match '^@@ -\d+(,\d+)? \+(\d+)') { $at = [int]$Matches[2]; continue }
        if ($line.StartsWith('+') -and -not $line.StartsWith('+++')) { Test-Line "${file}:$at" $line.Substring(1); $at++ }
    }
    $names = if ($Range) { git diff --name-only --diff-filter=AM $Range } else { git diff --cached --name-only --diff-filter=AM }
    foreach ($name in $names) {
        if ($name -match '(^|/)\.env(\..*)?$|\.(pem|key|pfx|p12)$|\.local\.(json|ps1)$|(^|/)\.local/') {
            $found += "${name}: a file of a kind that holds private settings or secrets"
        }
    }
}

if ($RequirePrivateAuthor) {
    $author = (git config user.email)
    if ($author -and $author -notmatch '@users\.noreply\.github\.com$') {
        $found += "commit author: commits here would be signed with $(Hide $author), not a no-reply address. Set one: git config user.email <id>+<login>@users.noreply.github.com"
    }
}

if ($found.Count -gt 0) {
    'Private-information check: STOPPED. Found:'
    $found | Select-Object -Unique | ForEach-Object { "  $_" }
    'Take it out, or if a line must stay, end it with "private-check: allow" and say why in the commit message.'
    exit 1
}
exit 0
