<#
.SYNOPSIS
  Sends one message by mail: a report after a run, or word at once that something is critical.

.DESCRIPTION
  Vesper has no mail service of its own and no address of its own. Each maintainer sends from
  an account that is theirs, through that account's own mail server, to whichever addresses
  they name. Everything about that is personal and is read from the maintainer's own files,
  never from this repository:

    the mail settings   a JSON file, by default mail.local.json in the maintainer's settings
                        folder (see -ConfigFile). git ignores *.local.json everywhere here.
    the password        never in a file as it is. On Windows it is kept encrypted for the one
                        Windows user (tools/set-mail-password.ps1 stores it); anywhere, it may
                        be given in an environment variable.

  The settings file:

    {
      "server": "smtp.example.com",        the account's sending server
      "port": 587,                          587 (the usual one; the connection is secured)
      "user": "sender@example.com",        what to sign in as
      "from": "sender@example.com",        the address the message comes from
      "fromName": "Vesper",                the name shown beside it
      "to": ["you@example.com"],           who gets it; any number of addresses
      "passwordFrom": "credential-file"    or "env:NAME_OF_A_VARIABLE"
    }

  Exit code 0 when the server took the message, 1 when it did not, 2 when the settings or the
  password are missing (nothing was tried).

.PARAMETER Subject
  The subject line.

.PARAMETER Body
  The text. Or give -BodyFile.

.PARAMETER To
  Addresses to send to, in place of the settings file's.

.PARAMETER ConfigFile
  The settings file. Default: the environment variable VESPER_MAIL_SETTINGS, then
  mail.local.json in the settings folder (%APPDATA%\vesper on Windows, ~/.config/vesper
  elsewhere), then .local/mail.local.json in this repository.

.PARAMETER WhatIf
  Show what would be sent and to where, and send nothing.

.PARAMETER Insecure
  For testing against a stand-in server on this computer only: no secured connection and no
  sign-in. Refused for any server but localhost.
#>
param(
    [Parameter(Mandatory = $true)][string]$Subject,
    [string]$Body = '',
    [string]$BodyFile = '',
    [string[]]$To = @(),
    [string]$ConfigFile = '',
    [switch]$WhatIf,
    [switch]$Insecure
)
$ErrorActionPreference = 'Stop'

function Get-SettingsFolder {
    if ($IsWindows -or $env:OS -eq 'Windows_NT') { Join-Path $env:APPDATA 'vesper' }
    else { Join-Path $HOME '.config/vesper' }
}

if (-not $ConfigFile) {
    $ConfigFile = @(
        $env:VESPER_MAIL_SETTINGS,
        (Join-Path (Get-SettingsFolder) 'mail.local.json'),
        (Join-Path (Split-Path $PSScriptRoot -Parent) '.local/mail.local.json')
    ) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}
if (-not $ConfigFile -or -not (Test-Path $ConfigFile)) {
    'Mail: no settings file was found. Nothing was sent. See the notes at the top of tools/send-mail.ps1.'
    exit 2
}
$mail = Get-Content $ConfigFile -Raw | ConvertFrom-Json
if ($To.Count -eq 0) { $To = @($mail.to) }
foreach ($need in 'server', 'port', 'from') {
    if (-not $mail.$need) { "Mail: the settings file has no `"$need`". Nothing was sent."; exit 2 }
}
if ($To.Count -eq 0) { 'Mail: nobody to send to. Nothing was sent.'; exit 2 }
if ($BodyFile) { $Body = Get-Content $BodyFile -Raw }

# The password, from where the settings say; never from the settings file itself.
$password = $null
if (-not $Insecure) {
    $source = if ($mail.passwordFrom) { "$($mail.passwordFrom)" } else { 'credential-file' }
    if ($source -like 'env:*') {
        $value = [Environment]::GetEnvironmentVariable($source.Substring(4))
        if ($value) { $password = ConvertTo-SecureString $value -AsPlainText -Force }
    }
    elseif ($source -eq 'credential-file') {
        $kept = Join-Path (Get-SettingsFolder) 'mail-password.xml'
        if (Test-Path $kept) { $password = Import-Clixml $kept }
    }
    if (-not $password) {
        "Mail: no password was found ($source). Nothing was sent. Store one with tools/set-mail-password.ps1."
        exit 2
    }
}
elseif ($mail.server -notin 'localhost', '127.0.0.1') {
    'Mail: -Insecure is for a stand-in server on this computer only. Nothing was sent.'
    exit 2
}

$count = @($To).Count
if ($WhatIf) {
    "Mail: would send `"$Subject`" ($($Body.Length) characters) to $count address(es) through $($mail.server):$($mail.port). Nothing was sent."
    exit 0
}

$message = [System.Net.Mail.MailMessage]::new()
try {
    $message.From = if ($mail.fromName) { [System.Net.Mail.MailAddress]::new($mail.from, $mail.fromName) } else { [System.Net.Mail.MailAddress]::new($mail.from) }
    foreach ($address in $To) { $message.To.Add($address) }
    $message.Subject = $Subject
    $message.SubjectEncoding = [Text.Encoding]::UTF8
    $message.Body = $Body
    $message.BodyEncoding = [Text.Encoding]::UTF8
    $client = [System.Net.Mail.SmtpClient]::new($mail.server, [int]$mail.port)
    $client.Timeout = 30000
    if (-not $Insecure) {
        $client.EnableSsl = $true
        $user = if ($mail.user) { $mail.user } else { $mail.from }
        $client.Credentials = [System.Net.NetworkCredential]::new($user, $password)
    }
    $client.Send($message)
    "Mail: sent `"$Subject`" to $count address(es)."
    exit 0
}
catch {
    # The reason, without the addresses or anything of the account.
    "Mail: not sent. $($_.Exception.GetType().Name): $($_.Exception.Message)"
    exit 1
}
finally {
    $message.Dispose()
    if ($client) { $client.Dispose() }
}
