# Ledger

A lightweight local recon data store for bug bounty hunting, built to be driven by an AI agent (e.g. Claude Code or Google Antigravity) instead of clicked through by hand.

Ledger keeps your targets, subdomains, notes, findings, and alerts in one place — a small FastAPI backend, a SQLite database, a CLI for agents to call, and a simple dashboard for you to look at. It's the "mapper" piece of a multi-agent recon workflow: hunting agents read and write to it, you read it back through the dashboard or the CLI, and nothing leaves your machine.

## Why

Running one big "go find bugs" agent burns context and produces unfocused output. Splitting the work across a hunting agent, a notes/brain-dump agent, and a shared data store keeps each agent focused and gives every agent — and you — a single source of truth about a target. Ledger is that shared store.

## Stack

- **API** — FastAPI + SQLite (`api/main.py`)
- **CLI** — `bbm`, a Click-based command-line tool agents call to read/write data (`cli/bbm.py`)
- **Dashboard** — single-page HTML/JS UI served by the same API (`web/index.html`)
- **Skill** — a `SKILL.md` that teaches an agent (Claude Code or Antigravity) how and when to use the `bbm` CLI (`skills/ledger/SKILL.md`)

No cloud, no external services, no signup. Everything runs on `localhost`.

## Quick start

```bash
git clone <this-repo>
cd ledger
mapper.bat            # Windows: creates venv, installs deps, starts the API on :8000
```

Then in a second terminal:

```bash
.venv\Scripts\python.exe cli\bbm.py target add --name "example-corp" --scope "*.example.com"
.venv\Scripts\python.exe cli\bbm.py target list
```

Open `http://localhost:8000/ui` to see the dashboard.

First time setting up a machine with nothing on it (no Python, no agent installed)? See [GUIDE.md](./GUIDE.md) for the full walkthrough.

## Structure

```
bb-mapper/
├── api/
│   └── main.py          ← FastAPI app: targets, subdomains, notes, findings, alerts, sessions
├── cli/
│   └── bbm.py            ← bbm CLI — what agents (and you) call
├── db/                    ← SQLite file lives here (created automatically)
├── web/
│   └── index.html         ← dashboard, served at /ui
├── skills/
│   └── ledger/
│       └── SKILL.md       ← agent skill — install into Claude Code or Antigravity's skills folder
├── mapper.bat              ← Windows launcher (venv + install + start)
└── requirements.txt
```

## Using it with an AI agent

Ledger's skill works with any agent that supports the Agent Skills standard (`SKILL.md`). Copy `skills/ledger/` into the right folder for whichever agent you're using:

**Claude Code**

```
%USERPROFILE%\.claude\skills\ledger\SKILL.md
```

**Google Antigravity**

```
%USERPROFILE%\.gemini\config\skills\ledger\SKILL.md
```

With the API running (`mapper.bat`), either agent will pick up the skill automatically when you ask it about targets, recon notes, or findings, and will drive `bbm` on your behalf.

## CLI reference

```
bbm target add --name <name> --scope <scope>
bbm target list
bbm note get    --target <id> [--sub <id>]
bbm note set     --target <id> [--sub <id>] --content <text>
bbm note append --target <id> [--sub <id>] --content <text>
bbm sub add      --target <id> --name <subdomain>
bbm sub update   --target <id> --name <subdomain> [--notable]
bbm finding add  --target <id> --title <title> --severity <sev>
bbm alert list
bbm session start/end
```

Run `bbm --help` or `bbm <command> --help` for the full flag list.

## Status

Functional — backend, CLI, dashboard, and skill are all wired and consistent with each other. Telegram/webhook alerting is scoped but not yet implemented.

## License

Personal tooling — adapt as you like. 