# Sending mail

Vesper can send mail: the report after a run, and word at once when something is critical. **Built and tested against a stand-in server; not yet tried against a real mail account.**

## Whose address it comes from

**Vesper has no mail service and no address of its own.** There is no "Vesper" that sends for everyone: each maintainer sends from an account that is theirs, through that account's own server, to whichever addresses they choose. Nothing about it is in this repository.

To have the mail come from an address made for the purpose, there are three ways, from least effort to most:

| Way | The address looks like | Needs |
|---|---|---|
| **A mail account made for Vesper** at any provider | `vesper.agent.something@<provider>` | A new free account, with an app password. A few minutes |
| **An alias of your own account**, where the provider has them | `you+vesper@<provider>` | An app password for your own account. The mail is plainly from you |
| **An address at a domain you own** | `vesper-agent@<your domain>` | A domain (a yearly fee), and either mail hosting for it or a sending service that lets you prove the domain is yours by adding records to it |

The first is the place to start: it gives a sender that is recognisably Vesper, costs nothing, and its password can be taken away without touching your own account. A domain is worth it only if you want the address for its own sake.

Whatever the address, the name shown beside it can be "Vesper".

## Setting it up

1. **Make the settings file**, `mail.local.json`, in your settings folder (`%APPDATA%\vesper` on Windows, `~/.config/vesper` elsewhere). git ignores `*.local.json` everywhere in this repository, but keep it out of the repository all the same.

   ```json
   {
     "server": "smtp.example.com",
     "port": 587,
     "user": "sender@example.com",
     "from": "sender@example.com",
     "fromName": "Vesper",
     "to": ["you@example.com"],
     "passwordFrom": "credential-file"
   }
   ```

   The server and port are your mail provider's for sending (port 587 is the usual one). `to` may hold any number of addresses.

2. **Store the password**, which should be an app password made for Vesper alone and not the account's own:

   ```
   pwsh -NoProfile -File tools/set-mail-password.ps1
   ```

   It asks without showing what is typed and keeps it encrypted for the one Windows user. On other systems give it in an environment variable and say so in the settings: `"passwordFrom": "env:VESPER_MAIL_PASSWORD"`.

3. **Try it** without sending, then for real:

   ```
   pwsh -NoProfile -File tools/send-mail.ps1 -Subject "A test from Vesper" -Body "It works." -WhatIf
   pwsh -NoProfile -File tools/send-mail.ps1 -Subject "A test from Vesper" -Body "It works."
   ```

## What it does and does not do

- **Exit code** 0 when the server took the message, 1 when it did not, 2 when the settings or the password are missing and nothing was tried.
- **What it prints** never includes an address or anything of the account: only the subject, the number of addresses, and on failure the kind of error.
- **The connection is secured and signed in**, always. The one exception, `-Insecure`, is for a stand-in server on the same computer when testing, and is refused for any other.
- **It sends plain text.** No attachments, no formatting.
- **The password is never in a file as it is**, never printed, and never passed on a command line.
- Port 465 (the older kind of secured connection) is not supported; use 587.

## Tested

Against a stand-in mail server on the same computer: a message to two addresses arrived whole, with the sender's name and the subject as given; a missing settings file, a missing password, and `-Insecure` with a server that is not this computer were each refused with exit code 2; `-WhatIf` sent nothing. **Not tested:** a real mail account, the secured connection, signing in, and the stored password being read back; these need an account to try against.
