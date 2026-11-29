---
name: ledger
description: >
  Read and write bug bounty recon data in Ledger through the `lgr` CLI.
  Use whenever the work involves a target program: logging a subdomain or asset,
  saving a finding or lead, updating the target note, recording a hunting session,
  raising or triaging an alert, or pulling a target summary before starting.
  Ledger is the single source of truth for all target intel: always write
  discoveries into it, never keep them only in conversation context.
---

# Ledger — Field Notes Interface

Ledger is persistent memory across hunting sessions. Every subdomain, lead and change
goes in here. Anything that stays only in your context dies when the session ends.

All commands are `lgr <group> <command>`. Output is JSON (except `note get`, which prints plain text).
Errors print `[ERROR <code>] ...` to stderr and exit 1; a 404 almost always means a wrong ID.

## Prerequisites

The Ledger API must be running before any `lgr` call works.

```
lgr status          # up? prints version and database path
lgr serve           # start it in the foreground
```

If `lgr status` says it cannot connect, start the server for the user and re-check:
- Linux/macOS: `nohup lgr serve >/dev/null 2>&1 &`
- Windows (PowerShell): `Start-Process lgr -ArgumentList serve -WindowStyle Hidden`
- Linux with a systemd user session may already run it: `systemctl --user status ledger`

`lgr` is on PATH; there is no repo path to remember. Non-default address: set `LEDGER_API=http://127.0.0.1:8001`.
Dashboard for the user: http://127.0.0.1:8000/ui/

## Start of every session

Pull the summary before doing anything else. It shows what is known, what was tried, and what is open:

```
lgr target list
lgr target summary <target_id>
```

New program? `lgr target add "example.com" --scope "*.example.com"` (names are unique).
IDs for subdomains and findings come from `lgr sub list <tid>` and `lgr finding list <tid>`.

## Notes

The target note is the running intelligence file on a program. Keep it dense, facts only.

```
lgr note get 3
lgr note append 3 "GraphQL introspection enabled on /graphql; worth chasing."
lgr note set 3 "Full replacement text"        # overwrites everything
lgr note get 3 --sub-id 12                     # note on one subdomain
```

Rules:
- Prefer `append`. `set` replaces the whole note, so run `note get` first and keep what is still true.
- Lead with what makes the target unique (stack, auth model, odd behaviour).
- Always record known endpoints, confirmed bypasses, and dead ends so work is not repeated.
- Facts, not narration of your session.
- Do not store credentials, tokens or session cookies in notes. The database is plain text on disk.

## Subdomains / assets

```
lgr sub list 3
lgr sub add 3 "app.example.com" --status-code 200
lgr sub update <sub_id> --status-code 200        # status changed
lgr sub update <sub_id> --notable                # flag as high interest
lgr sub update <sub_id> --not-notable            # unflag
```

Mark notable if it responded unexpectedly, runs old or different software, exposes endpoints the main app
does not, or is named admin, internal, legacy, staging, api, dev, dashboard, manage.

## Findings

Findings are leads, not confirmed bugs. Log early, refine status as evidence arrives.

Severity: `critical` `high` `medium` `low` `info`
Status: `lead` → `suspicious` → `confirmed` → `reported`

```
lgr finding list 3 [--status confirmed]
lgr finding add 3 high "IDOR on /api/invoices: userId not validated" \
    --desc "GET /api/invoices?userId=X returns any user's invoices. No ownership check." \
    --status suspicious --sub-id 12
lgr finding update <finding_id> --status confirmed [--severity high --title "..." --desc "..."]
```

- Title: one line that tells the whole story (what and where).
- Description: endpoint, method, parameter, observed behaviour.
- Do not raise status without evidence. `lead` means "worth investigating".

## Alerts

Alerts are change events. A monitor creates them; you triage them.

```
lgr alert list --unread [--target-id 3]
lgr alert add 3 status_changed "legacy.example.com: 403 -> 200" [--sub-id 12]
lgr alert ack <alert_id>
lgr alert notable <alert_id>       # flag for immediate attention
```

## Sessions

Create one at the start of every hunting run to track progress over time.
Name format: `<focus-area>-<date>`, for example `api-endpoints-2026-11-29`.

```
lgr session create 3 "auth-deep-dive-2026-11-29"
lgr session list 3
```

## Shell quoting

Quote every free-text argument. Inside double quotes, `$`, backticks and `!` can be expanded by the shell
(bash/zsh) and `$` and backtick by PowerShell. For text containing them use single quotes (`'...'`).
Keep notes to plain ASCII punctuation where possible to avoid terminal encoding problems on Windows.

## Housekeeping

- `lgr target delete <id>` removes the target and everything under it (subdomains, findings, notes, alerts,
  sessions) and cannot be undone. Only run it when the user explicitly asks.
- `lgr db backup [file]` makes a safe copy of the database; `lgr db path` shows where it lives.
- If anything misbehaves (cannot connect, wrong data, missing command), use the `ledger-debug` skill.
