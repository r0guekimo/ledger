# Ledger — Full Setup Guide (Starting From Zero)

This assumes your Windows machine has **nothing** related to this project installed yet —
no Python, no AI coding agent, no Git. We'll install everything in order.

This guide supports two agents — pick whichever you use: **Claude Code** or **Google Antigravity**. Steps that differ between them are marked.

---

## Part 1 — Install Python

1. Go to https://www.python.org/downloads/
2. Download the latest Python 3.x installer for Windows.
3. Run it. **On the first screen, check the box "Add Python to PATH"** before clicking Install. This is the step people miss — if you skip it, none of the commands below will work.
4. Verify it worked. Open **PowerShell** (search "PowerShell" in the Start menu) and run:

   ```
   python --version
   ```

   You should see something like `Python 3.12.x`. If you instead get `'python' is not recognized...`, Python wasn't added to PATH — rerun the installer and check that box.

---

## Part 2 — Install your AI agent

Pick **one** of the following (or both, if you want to switch between them later).

### Option A — Claude Code

1. Go to https://code.claude.com (or wherever Anthropic's current install docs point — search "install Claude Code" if this link has moved) and follow the Windows install instructions.
2. Once installed, open PowerShell and run:

   ```
   claude --version
   ```

   to confirm it's on PATH.
3. Sign in / authenticate when prompted (Claude Code will walk you through this on first run).

### Option B — Google Antigravity

1. Go to https://antigravity.google (search "download Google Antigravity" if this link has moved) and download the Windows installer.
2. Run the installer, then open Antigravity and sign in with your Google account when prompted.
3. Open the Antigravity IDE — it should look like a familiar VS Code–style editor with an Agent Panel for chatting with the agent.

You don't need to deeply configure either one yet — we just need it installed and able to launch.

---

## Part 3 — Get the Ledger project onto your machine

1. Pick a folder to keep your projects in, e.g. `C:\Users\<you>\projects\`.
2. Extract the `bb-mapper` folder (from the zip you were given) into that folder, so you end up with:

   ```
   C:\Users\<you>\projects\bb-mapper\
   ├── api\
   │   └── main.py
   ├── cli\
   │   └── bbm.py
   ├── db\                  ← empty, gets created/filled automatically
   ├── web\
   │   └── index.html
   ├── skills\
   │   └── ledger\
   │       └── SKILL.md
   ├── mapper.bat
   └── requirements.txt
   ```

3. Open PowerShell, navigate into it:

   ```
   cd C:\Users\<you>\projects\bb-mapper
   ```

---

## Part 4 — Start the server for the first time

Double-click `mapper.bat`, **or** run it from PowerShell:

```
.\mapper.bat
```

What this does, automatically, the first time:
- Creates a Python virtual environment in `.venv\`
- Installs `fastapi`, `uvicorn`, `click`, `httpx` from `requirements.txt`
- Starts the API server on `http://localhost:8000`

You'll see output ending in something like:

```
[start] Launching Ledger API on http://localhost:8000 ...
[start] Dashboard: http://localhost:8000/ui
[start] Docs:      http://localhost:8000/docs
INFO:     Uvicorn running on http://127.0.0.1:8000
```

**Leave this PowerShell window open.** This is your server — closing the window stops it. Every time you want to use Ledger, this needs to be running in the background.

### Confirm it's alive
Open a browser and go to:

```
http://localhost:8000/ui
```

You should see the Ledger dashboard (empty — no targets yet). That confirms the server, the database, and the dashboard are all working.

---

## Part 5 — Confirm the CLI works

Open a **second** PowerShell window (leave the server running in the first one), `cd` into the same folder, and run:

```
.venv\Scripts\python.exe cli\bbm.py target list
```

Expected output: `[]` (empty list — you have no targets yet). That's success. If instead you get a connection error, go to the **Troubleshooting** section below.

To save typing, you can also activate the venv in this second window so you just type `python` instead of the full path:

```
.venv\Scripts\activate
python cli\bbm.py target list
```

---

## Part 6 — Add your first target

```
python cli\bbm.py target add --name "example-corp" --scope "*.example.com"
```

Then confirm it shows up:

```
python cli\bbm.py target list
```

Refresh `http://localhost:8000/ui` in your browser — you should see it appear there too. If both the CLI and the dashboard show it, your whole stack (DB ↔ API ↔ CLI ↔ dashboard) is wired correctly end to end.

---

## Part 7 — Wire the skill into your agent

Follow whichever option matches what you installed in Part 2.

### Option A — Claude Code

1. Find your Claude Code skills folder. On Windows this is typically:

   ```
   %USERPROFILE%\.claude\skills\
   ```

   (i.e. `C:\Users\<you>\.claude\skills\`)

2. Copy the whole `ledger` folder there, so you end up with:

   ```
   C:\Users\<you>\.claude\skills\ledger\SKILL.md
   ```

3. Start Claude Code in your bug-bounty working directory:

   ```
   claude
   ```

4. With the Ledger server still running (Part 4), ask Claude Code something that should trigger the skill, e.g.:

   > "List my current targets in Ledger"

   Claude Code should read the skill, run `python cli\bbm.py target list` (adjusting the path to wherever you put `bb-mapper`), and report back your one target from Part 6.

If it doesn't pick up the skill automatically, you can reference it directly inside Claude Code with `/ledger` (skill name) or just paste the path to `bb-mapper` when you ask it to use Ledger, so it knows where the CLI lives.

### Option B — Google Antigravity

1. Find your Antigravity global skills folder. On Windows this is typically:

   ```
   %USERPROFILE%\.gemini\config\skills\
   ```

   (i.e. `C:\Users\<you>\.gemini\config\skills\`)

2. Copy the whole `ledger` folder there, so you end up with:

   ```
   C:\Users\<you>\.gemini\config\skills\ledger\SKILL.md
   ```

3. Open Antigravity and load your bug-bounty working directory as the workspace.

4. With the Ledger server still running (Part 4), ask Antigravity something that should trigger the skill, e.g.:

   > "List my current targets in Ledger"

   Antigravity compares your request against the skill's description and auto-loads it when it matches — no explicit invocation needed. It should then run `python cli\bbm.py target list` (adjusting the path to wherever you put `bb-mapper`) and report back your one target from Part 6.

If it doesn't pick up the skill automatically, paste the path to `bb-mapper` when you ask it to use Ledger, so it knows where the CLI lives. Note that Antigravity's exact skills folder path can shift between releases — check Antigravity's own settings/skills panel if the path above doesn't work.

---

## Part 8 — Daily use from here on

Every time you want to use Ledger:

1. Open PowerShell, `cd` into `bb-mapper`, run `.\mapper.bat`. Leave it running.
2. Open Claude Code or Antigravity in your working directory as normal.
3. Talk to your agent about your targets, notes, findings — it'll use the `ledger` skill and the `bbm` CLI automatically when relevant.
4. Check `http://localhost:8000/ui` any time you want a visual view instead of going through the agent.

You only need to reinstall dependencies (Part 4's automatic step) again if you delete `.venv\` or move the project to a new machine.

---

## Troubleshooting

**`[ERROR] Cannot connect to BB-Mapper at http://localhost:8000`**
The server (Part 4) isn't running, or was closed. Open PowerShell, `cd` into `bb-mapper`, run `.\mapper.bat` again.

**`'python' is not recognized as an internal or external command`**
Python isn't on PATH. Reinstall Python and check "Add Python to PATH" during setup (Part 1, step 3).

**`mapper.bat` flashes and closes immediately**
Run it from PowerShell instead of double-clicking, so you can read the error:
```
cd C:\Users\<you>\projects\bb-mapper
.\mapper.bat
```

**Port 8000 already in use / address already in use**
Something else is using port 8000. Either close that other program, or run the server manually on a different port:
```
.venv\Scripts\python.exe -m uvicorn api.main:app --port 8001 --reload
```
and pass `--api http://localhost:8001` to `bbm.py` commands (check `bbm.py --help` for the exact flag name).

**Dashboard loads but is blank / targets don't show up**
Hard refresh the browser (Ctrl+F5). The dashboard calls the same API as the CLI — if the CLI shows your data correctly, this is just a stale page.

**My agent doesn't seem to know about the skill**
For Claude Code, confirm the file is literally at `C:\Users\<you>\.claude\skills\ledger\SKILL.md`. For Antigravity, confirm it's at `C:\Users\<you>\.gemini\config\skills\ledger\SKILL.md`. In both cases it must not be nested one level deeper or shallower. Restart the agent after adding it.

**I deleted/moved the project folder and now nothing works**
The CLI and `main.py` both compute paths relative to their own location, so as long as the folder structure (`api/`, `cli/`, `db/`, `web/` all siblings) stays intact, you can move the whole `bb-mapper` folder anywhere. Just `cd` to the new location before running `mapper.bat` again — it'll recreate `.venv` there if needed. 