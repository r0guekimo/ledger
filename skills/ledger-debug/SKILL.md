---
name: ledger-debug
description: >
  Diagnose and fix problems with the Ledger (bb-mapper) recon system itself —
  the FastAPI server, the bbm CLI, the SQLite database, the dashboard, or the
  Claude Code skill wiring. Use when the user reports something broken,
  confusing, or not working with Ledger/bbm/the mapper — connection errors,
  the server won't start, the CLI errors out, the dashboard is blank, data
  isn't showing up, the skill isn't triggering, port conflicts, path issues,
  or anything that smells like "this used to work" / "I changed something and
  now it's broken." This is distinct from the `ledger` skill, which is for
  normal day-to-day use (adding targets, notes, findings). This skill is for
  when normal use isn't working.
---

# Ledger Debug — System Diagnostics

## Architecture (so you don't need it re-explained every time)

```
bb-mapper/
├── api/main.py        ← FastAPI app. Owns the DB. Serves the dashboard at /ui.
├── cli/bbm.py          ← Click CLI. Talks to api/main.py over HTTP (default http://localhost:8000).
├── db/                 ← SQLite file lives here. Created automatically by main.py on first run.
├── web/index.html      ← Dashboard. Pure JS, calls the same HTTP API as bbm.py.
├── mapper.bat           ← Windows launcher: creates venv, installs requirements.txt, runs uvicorn.
└── skills/ledger/       ← The day-to-day-use skill, lives at ~/.claude/skills/ledger/ when installed.
```

Key fact: **everything is one process** (`api/main.py` via uvicorn) plus thin clients (`bbm.py`, `index.html`)
that both just make HTTP calls to it. If the server isn't running, nothing else works — that's the
single most common root cause and the first thing to check, always.

Path math: `main.py` computes `BASE_DIR` as its own parent's parent — i.e. it assumes it lives at
`<repo-root>/api/main.py` with `db/` and `web/` as sibling folders under the same repo root. If someone
moved `main.py` out of `api/`, or flattened the folder structure, this breaks silently (wrong DB path,
404 on the dashboard) rather than erroring loudly.

## Diagnostic procedure — work through in order, stop at the first failure

1. **Is the server actually running?**
   Ask the user, or check for a process listening on port 8000. The symptom is always the same:
   `[ERROR] Cannot connect to BB-Mapper at http://localhost:8000` from `bbm.py`, or the dashboard
   not loading at all. Fix: `cd` into `bb-mapper`, run `mapper.bat` (or `uvicorn api.main:app --port 8000 --reload`
   manually). This single check resolves the large majority of "it's not working" reports.

2. **Did `mapper.bat` actually succeed, or did it fail silently?**
   `mapper.bat` creates a venv and pip-installs on first run. If Python isn't on PATH, or pip install
   fails (no internet, version conflict), the script prints an error and exits — but if launched by
   double-click rather than from a terminal, the window can close before the user reads it. Always
   ask them to run it **from an open PowerShell window** (`.\mapper.bat`) so the error is visible, not
   double-clicked from Explorer.

3. **Is it a fresh install missing Python or Claude Code?**
   `python --version` should return 3.x. If "not recognized," Python isn't on PATH — needs reinstalling
   with "Add Python to PATH" checked. This is a setup problem, not a code problem — don't go looking
   for bugs in `main.py`/`bbm.py` if this is the actual cause.

4. **Path / folder structure intact?**
   Confirm `api/`, `cli/`, `db/`, `web/` are siblings under the same root, and that `main.py` is at
   `api/main.py` (not flattened, not nested deeper). If the user says "I moved things around" or
   "I reorganized the folder," check this first — `main.py`'s path math depends on this exact layout.

5. **Port conflict?**
   "Address already in use" on startup means something else (maybe an old `mapper.bat` window still
   open) already holds port 8000. Check for a leftover server process before assuming a code bug.

6. **Stale data / dashboard looks wrong but CLI is fine (or vice versa)?**
   Both `bbm.py` and `index.html` hit the same API — if one shows data correctly and the other doesn't,
   it's a client-side issue (browser cache → hard refresh with Ctrl+F5; or a CLI argument typo), not a
   server bug. If *neither* shows data that should be there, check the actual SQLite file in `db/` and/or
   add a debug print in the relevant `main.py` endpoint to confirm what's actually being queried.

7. **Skill not triggering in Claude Code?**
   Check the skill is at exactly `~/.claude/skills/ledger/SKILL.md` (Windows: `%USERPROFILE%\.claude\skills\ledger\SKILL.md`),
   not nested differently. Confirm Claude Code was restarted after adding it. If it's present and still
   not triggering, the skill's `description` frontmatter may need to be more specific to the phrasing
   being used — that's a skill-tuning issue, not a server issue.

## Known past issues (already fixed, but check if a fix regressed)

- `bbm.py`'s connection-error message used to say `start.bat` while `SKILL.md` said `mapper.bat`, and
  neither file existed. Both now correctly point to `mapper.bat`, which now exists. If this error message
  reappears or the launcher file goes missing again, that's a regression of this exact issue — recreate
  `mapper.bat` and re-check `bbm.py`'s `except httpx.ConnectError` block for a consistent reference.
- The project was originally delivered as flat files (no `api/cli/db/web` subfolders), which silently
  breaks `main.py`'s path math. If someone re-flattens the structure during a refactor, this is the
  reason things stop working even though no logic changed.

## When debugging live

- Ask for the exact error text and the exact command that produced it — don't guess from a vague
  "it's not working."
- Reproduce locally if you have computer access: walk the same diagnostic order above rather than
  reading code top-to-bottom hunting for bugs blind.
- If you find and fix a real bug (not a setup/environment issue), check whether the same inconsistency
  exists in more than one place — the `start.bat`/`mapper.bat` mismatch existed in two files at once
  (the SKILL.md and the CLI's own error message), and only fixing one would have left it half-broken.
- After any fix, re-state in plain terms what was wrong and what changed — don't just say "fixed it."
