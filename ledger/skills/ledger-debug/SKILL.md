---
name: ledger-debug
description: >
  Diagnose and fix problems with Ledger itself — the FastAPI server, the lgr CLI,
  the SQLite database, the dashboard, or agent skill wiring. Use when the user
  reports something broken, confusing, or not working with Ledger/lgr — connection
  errors, the server won't start, the CLI errors out, the dashboard is blank, data
  isn't showing up, the skill isn't triggering, port conflicts, or anything that
  smells like "this used to work". Distinct from the `ledger` skill, which is for
  normal day-to-day use (targets, notes, findings).
---

# Ledger Debug — System Diagnostics

## Architecture

```
ledger/            ← the installed Python package
├── api.py         ← FastAPI app. Owns the DB. Serves the dashboard at /ui/
├── cli.py         ← Click CLI (`lgr`). Thin HTTP client of api.py, plus `serve`, `db`, `install-skill`
├── paths.py       ← decides where the DB lives (per OS, see below)
├── web/index.html ← dashboard; same HTTP API as the CLI
└── skills/        ← bundled agent skills (`lgr install-skill` copies them out)
```

Everything is one server process (`lgr serve`) plus thin clients (the CLI, the dashboard).
If the server isn't running, nothing works — that is the most common root cause. Check it first.

Database location (override with `LEDGER_HOME` for a directory or `LEDGER_DB` for a file):
- Linux:   `~/.local/share/ledger/ledger.db` (honours `$XDG_DATA_HOME`)
- macOS:   `~/Library/Application Support/Ledger/ledger.db`
- Windows: `%APPDATA%\Ledger\ledger.db`

`lgr db path` prints the exact file the server will use.

## Diagnostic procedure — in order, stop at the first failure

1. **Is the server running?** `lgr status`. If it says `Cannot connect to Ledger at ...`, run
   `lgr serve` (foreground) or, on Linux, `systemctl --user status ledger` / `journalctl --user -u ledger -e`.
2. **Is `lgr` on PATH?** `lgr --version`. "command not found" → the install step didn't finish or
   `~/.local/bin` (Linux) / the Python Scripts dir (Windows) isn't on PATH. Re-run the installer.
3. **Wrong address / port conflict?** "Address already in use" means another process holds the port
   (often an old `lgr serve`). Use `lgr serve --port 8001` and `export LEDGER_API=http://127.0.0.1:8001`.
4. **Wrong database / "my data vanished"?** Compare `lgr status` (`db` field) with where you expect the
   data. Pre-2.0 data lived in the repo's `db/bb_mapper.db`; bring it over with
   `lgr db import path/to/bb_mapper.db`. Back up anytime with `lgr db backup`.
5. **HTTP 400 on every browser/curl request?** Ledger rejects Host headers other than
   localhost/127.0.0.1 (anti DNS-rebinding). Use `http://127.0.0.1:8000/ui/`, not a LAN IP or hostname.
6. **Dashboard blank but CLI fine?** Hard refresh (Ctrl+F5 / Ctrl+Shift+R). Both hit the same API.
7. **Agent not using the skill?** Run `lgr install-skill --agent claude` (or `antigravity`, `both`).
   Restart the agent. Skills land in `~/.claude/skills/` or `~/.gemini/config/skills/`.

## Known past issues

- Pre-2.0 CLI was `bbm` and the launcher was `mapper.bat`; both are gone. `lgr serve` replaces the
  launcher; `BBM_API` is still honoured as a fallback for `LEDGER_API`.
- Pre-2.0 paths were computed relative to the repo folder (`api/`, `db/`, `web/` as siblings), which broke
  silently when folders were moved. 2.0 installs as a package and no longer depends on layout.
- Pre-2.0 allowed any website to read the API via `CORS: *`. 2.0 sends no CORS headers.

## When debugging live

- Get the exact error text and the exact command that produced it.
- Walk the order above; don't read code top-to-bottom hunting blind.
- After a fix, say in plain terms what was wrong and what changed.
