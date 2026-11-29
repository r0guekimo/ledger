# Ledger

A lightweight local recon data store for bug bounty hunting, built to be driven by an AI agent (Claude Code, Google Antigravity, …) instead of clicked through by hand.

Ledger keeps your targets, subdomains, notes, findings, and alerts in one place: a small FastAPI backend, a SQLite database, a CLI (`lgr`) for agents to call, and a dashboard for you to read. Everything runs on `127.0.0.1`. No cloud, no signup.

> **v2.0** — one codebase for **Linux, Windows and macOS**. The CLI is now `lgr` (it was `bbm`), and Ledger installs as a proper package instead of running from a repo folder.

## Install

### Linux / macOS

```bash
git clone https://github.com/r0guekimo/ledger.git && cd ledger
./scripts/linux/install.sh --skills          # add --service for a background systemd user service
lgr serve                                     # http://127.0.0.1:8000/ui/
```

Needs Python 3.10+ (`sudo apt install python3 python3-venv` on Debian/Ubuntu/Kali). Or grab `ledger-<ver>-linux.tar.gz` from Releases and run the `install.sh` inside it.

### Windows

```powershell
git clone https://github.com/r0guekimo/ledger.git ; cd ledger
.\scripts\windows\ledger.bat                  # first run installs, then starts the server
```

Or download `ledger-<ver>-windows.zip` from Releases. To use `lgr` from any terminal, add `%LOCALAPPDATA%\Ledger\app\Scripts` to PATH.

### Any OS, via pip

```bash
pip install .            # or: pipx install .
lgr install-skill --agent both
lgr serve
```

## Quick start

```bash
lgr status                                           # is the server up?
lgr target add "example-corp" --scope "*.example.com"
lgr sub add 1 "admin.example.com" --status-code 403
lgr sub update 1 --notable
lgr finding add 1 high "IDOR on /api/invoices" --desc "userId not validated" --status suspicious
lgr note append 1 "JWT auth, admin panel at /manage"
lgr target summary 1                                 # full dump — run this at the start of every session
```

## CLI reference

```
lgr serve [--host H] [--port P] [--reload]      start API + dashboard
lgr status                                       health check (version, db path)

lgr target  list | add NAME [--scope S] | get ID | summary ID | delete ID
lgr note    get ID [--sub-id N] | set ID TEXT | append ID TEXT
lgr sub     list TID | add TID URL [--status-code N] | update SID [--status-code N] [--notable|--not-notable]
lgr finding list TID [--status S] | add TID SEVERITY TITLE [--desc D --status S --sub-id N] | update FID [...]
lgr alert   list [--unread] [--target-id N] | add TID TYPE MSG | ack AID | notable AID
lgr session list TID | create TID NAME

lgr db path | backup [DEST] | import OLD.db [--force]
lgr install-skill [--agent claude|antigravity|both] [--dir PATH]
```

Severity: `critical high medium low info`. Finding status: `lead → suspicious → confirmed → reported`.

## Where your data lives

| OS      | Path                                      |
|---------|-------------------------------------------|
| Linux   | `~/.local/share/ledger/ledger.db`         |
| macOS   | `~/Library/Application Support/Ledger/`   |
| Windows | `%APPDATA%\Ledger\ledger.db`              |

Override with `LEDGER_HOME` (directory) or `LEDGER_DB` (file). Point the CLI at a non-default server with `LEDGER_API`.

### Upgrading from the old `bbm` / `mapper.bat` version

Your old data is in the repo's `db/bb_mapper.db`. Bring it over once:

```bash
lgr db import path/to/old/db/bb_mapper.db
```

`BBM_API` is still honoured as a fallback for `LEDGER_API`.

## Security notes

Ledger has no authentication, so it binds to loopback by default and warns if you change that. It rejects requests whose `Host` header isn't `localhost`/`127.0.0.1` (blocks DNS-rebinding) and sends no CORS headers, so other websites open in your browser cannot read your recon data. Treat the database file like any other sensitive recon artifact.

## Development

```bash
pip install -e ".[dev]" && pytest
```

Releases: push a `v*` tag; CI builds the wheel plus per-OS bundles and attaches them to the GitHub release.

## Layout

```
ledger/            package: api.py, cli.py, paths.py, web/ (dashboard), skills/ (agent skills)
scripts/linux/     install.sh
scripts/windows/   ledger.bat
packaging/         ledger.service (systemd user unit)
tests/             pytest suite
```

See [GUIDE.md](./GUIDE.md) for a from-zero walkthrough.
