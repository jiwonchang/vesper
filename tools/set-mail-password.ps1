<#
.SYNOPSIS
  Stores the password Vesper sends mail with, on this computer, for this user only.

.DESCRIPTION
  Asks for the password without showing it and keeps it encrypted in the maintainer's settings
  folder (%APPDATA%\vesper\mail-password.xml). Windows encrypts it for the one Windows user:
  another user, or another computer, cannot read it. It is never written as it is, never shown,
  and never goes near a repository.

  For most mail accounts this should be an "app password" made for Vesper alone, not the
  account's own password: it can be taken away again without touching the account.

  Windows only. Elsewhere, give the password in an environment variable and name it in the
  mail settings: "passwordFrom": "env:NAME_OF_A_VARIABLE".

.PARAMETER Remove
  Delete the stored password.
#>
param([switch]$Remove)
$ErrorActionPreference = 'Stop'

if (-not ($IsWindows -or $env:OS -eq 'Windows_NT')) {
    'This keeps a password with Windows'' own protection and works on Windows only. Elsewhere use an environment variable; see the notes at the top of this file.'
    exit 2
}
$folder = Join-Path $env:APPDATA 'vesper'
$kept = Join-Path $folder 'mail-password.xml'
if ($Remove) {
    if (Test-Path $kept) { Remove-Item $kept -Force; 'The stored mail password is deleted.' } else { 'There was no stored mail password.' }
    exit 0
}
New-Item -ItemType Directory -Force $folder | Out-Null
$password = Read-Host 'The password to send mail with (an app password made for Vesper; it is not shown)' -AsSecureString
if ($password.Length -eq 0) { 'Nothing was entered; nothing was stored.'; exit 2 }
$password | Export-Clixml $kept
"Stored, for this Windows user only, in $kept"
