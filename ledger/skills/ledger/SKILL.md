---
name: ledger
description: >
  Read or write bug bounty reconnaissance data using the lgr CLI.
  Use when any part of the workflow needs to log a subdomain, save a finding,
  update target notes, record a session, add an alert, or pull a target summary.
  This is the single source of truth for all target intel — always write discoveries
  here, never only in conversation context.
---

# Ledger — Field Notes Interface

The Ledger is your persistent memory across hunting sessions. Every subdomain you
find, every lead you hit, every change you notice — it goes in here. If it stays only
in your context, it dies when the session ends.

## Prerequisites

The Ledger API must be running before any `lgr` call will work.
```
lgr serve           ← start it (Windows, Linux, macOS — same command)
lgr status          ← confirm it's up (prints version + database path)
```
On Linux you can run it as a background service instead: `systemctl --user enable --now ledger`.

`lgr` is installed on PATH — there is no repo path to remember. If the API is on a
different address, set `LEDGER_API=http://127.0.0.1:8001` in the environment.

---

## Targets

A target is a program or scope entry — the top-level container for everything.

```
lgr target list
lgr target add "example.com" --scope "*.example.com"
lgr target get 3
lgr target summary 3        ← full dump: note + subs + findings + alerts
```

---

## Notes

The target note is your running intelligence file on a program. Keep it dense.
Update it often. The braindump agent reads it to stay in sync between sessions.

```
lgr note get 3
lgr note set 3 "Auth via JWT. Admin panel at /manage. Rate limiting broken on /api/v2."
lgr note append 3 "Found GraphQL introspection enabled on /graphql — worth chasing."
```

Rules for target notes:
- Lead with what makes this target unique (tech stack, auth model, special behaviors)
- Always record: known endpoints, confirmed bypasses, dead ends (so you don't repeat them)
- Do not narrate your session — write facts only, as dense as possible

---

## Subdomains / Assets

```
lgr sub list 3
lgr sub add 3 "app.example.com" --status-code 200
lgr sub add 3 "legacy.example.com" --status-code 403
lgr sub update <sub_id> --status-code 200   ← status changed
lgr sub update <sub_id> --notable           ← flag as high interest
```

Mark a subdomain as notable if:
- It responded differently than expected
- It runs old software or a different stack
- It has endpoints the main app doesn't
- It's named: admin, internal, legacy, staging, api, dev, dashboard, manage

---

## Findings

Findings are leads, not confirmed bugs — log them early, refine status over time.

Severity: `critical` `high` `medium` `low` `info`
Status:   `lead` → `suspicious` → `confirmed` → `reported`

```
lgr finding list 3
lgr finding list 3 --status confirmed
lgr finding add 3 high "IDOR on /api/invoices — userId param not validated" \
    --desc "GET /api/invoices?userId=X returns any user's invoices. No ownership check." \
    --status suspicious --sub-id 12
lgr finding update <finding_id> --status confirmed
```

Logging rules:
- Title should be a one-liner that tells the whole story: what + where
- Description should include: endpoint, method, parameter, observed behavior
- Don't upgrade status without evidence — lead means "worth investigating"

---

## Alerts

Alerts are change events. The monitor agent creates them. You triage them.

```
lgr alert list --unread
lgr alert list --target-id 3
lgr alert add 3 "status_changed" "legacy.example.com: 403 → 200"
lgr alert ack <alert_id>
lgr alert notable <alert_id>    ← flag for immediate attention
```

---

## Sessions

Create a session at the start of every hunting run so you can track progress over time.

```
lgr session create 3 "auth-deep-dive-2026-06-23"
lgr session list 3
```

Name format suggestion: `<focus-area>-<date>` e.g. `api-endpoints-2026-06-23`

---

## Priority pattern: always pull summary before you start

At the top of every session, before doing anything else:
```
lgr target summary <target_id>
```
This gives you the full picture: what's known, what's been tried, what's open.
Use it to avoid duplicating work from previous sessions.
