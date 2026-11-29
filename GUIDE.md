# Ledger — Setup Guide (from zero)

Covers Linux, Windows and macOS. Pick your section for install; everything after that is identical.

## 1. Install

### Linux / macOS
1. Make sure Python 3.10+ exists: `python3 --version`. On Debian/Ubuntu/Kali: `sudo apt install python3 python3-venv git`.
2. ```bash
   git clone https://github.com/r0guekimo/ledger.git && cd ledger
   ./scripts/linux/install.sh --skills
   ```
3. If it prints a PATH note, add `export PATH="$HOME/.local/bin:$PATH"` to `~/.bashrc` / `~/.zshrc` and reopen the terminal.
4. Check: `lgr --version`

Optional background service (starts at login, no terminal needed): `./scripts/linux/install.sh --service`, then `systemctl --user status ledger`.

### Windows
1. Install Python 3.10+ from python.org and tick **"Add Python to PATH"** on the first screen. Check with `python --version`.
2. In PowerShell: `git clone https://github.com/r0guekimo/ledger.git ; cd ledger`
3. Run `.\scripts\windows\ledger.bat` — first run creates the environment and installs; it then starts the server. Run it from PowerShell (not double-click) so errors stay visible.
4. For `lgr` in other terminals, add `%LOCALAPPDATA%\Ledger\app\Scripts` to PATH, then:
   `lgr install-skill --agent both`

## 2. Start the server

```
lgr serve
```
Leave it running (or use the Linux service). Open http://127.0.0.1:8000/ui/ — you should see an empty dashboard. In another terminal: `lgr status`.

## 3. First target

```
lgr target add "example-corp" --scope "*.example.com"
lgr target list
```
It should appear in the dashboard too.

## 4. Connect your agent

`lgr install-skill --agent claude` (→ `~/.claude/skills/`), `--agent antigravity` (→ `~/.gemini/config/skills/`), or `--agent both`. Restart the agent, then ask: *"List my targets in Ledger."* No repo path needed — the skill just calls `lgr`.

## 5. Daily use

Start `lgr serve` (or rely on the service), talk to your agent, check the dashboard whenever you want. Back up with `lgr db backup`.

## Upgrading from the old bbm version

`lgr db import path/to/old/db/bb_mapper.db` — one time. Details in the README.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Cannot connect to Ledger at ...` | Server isn't running: `lgr serve` |
| `lgr: command not found` | Add `~/.local/bin` (Linux) or the Scripts folder (Windows) to PATH |
| `Address already in use` | `lgr serve --port 8001` and `export LEDGER_API=http://127.0.0.1:8001` |
| Data missing after upgrade | `lgr status` shows the db path in use; import the old file with `lgr db import` |
| 400 errors in browser/curl | Use `127.0.0.1` or `localhost`, not a LAN IP/hostname |
| Dashboard blank | Hard refresh (Ctrl+Shift+R) |
| Agent ignores the skill | Re-run `lgr install-skill`, restart the agent |
| `venv module missing` (Linux) | `sudo apt install python3-venv` |
