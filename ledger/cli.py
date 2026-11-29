#!/usr/bin/env python3
"""
lgr — Ledger CLI
Talks to the Ledger API (default http://127.0.0.1:8000, override with LEDGER_API).
Start the API with:  lgr serve
"""

import json
import os
import shutil
import sqlite3
import stat
import sys
from pathlib import Path

import click
import httpx

from . import __version__
from .paths import data_dir, db_path

# BBM_API is the pre-2.0 name; still honoured so old setups keep working.
API = os.environ.get("LEDGER_API") or os.environ.get("BBM_API") or "http://127.0.0.1:8000"


def api(method: str, path: str, **kwargs):
    """Make an API call and return parsed JSON. Exits on error."""
    url = f"{API}{path}"
    try:
        r = httpx.request(method, url, timeout=10, **kwargs)
    except httpx.ConnectError:
        click.echo(f"[ERROR] Cannot connect to Ledger at {API}", err=True)
        click.echo("  Start it with:  lgr serve", err=True)
        sys.exit(1)
    except httpx.HTTPError as e:
        click.echo(f"[ERROR] {type(e).__name__}: {e}", err=True)
        sys.exit(1)
    if r.status_code == 204:
        return None
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except Exception:
            detail = r.text
        click.echo(f"[ERROR {r.status_code}] {detail}", err=True)
        sys.exit(1)
    return r.json()


def out(data):
    """Pretty-print JSON output"""
    click.echo(json.dumps(data, indent=2, default=str, ensure_ascii=False))


# ─────────────────────────────────────────────────────────────────────────────
# CLI root
# ─────────────────────────────────────────────────────────────────────────────
@click.group()
@click.version_option(__version__, prog_name="lgr")
def cli():
    """Ledger CLI — manage your bug bounty recon data"""
    pass


# ─────────────────────────────────────────────────────────────────────────────
# target
# ─────────────────────────────────────────────────────────────────────────────
@cli.group()
def target():
    """Manage targets"""
    pass

@target.command("list")
def target_list():
    """List all targets"""
    out(api("GET", "/targets"))

@target.command("add")
@click.argument("name")
@click.option("--scope", default="", help="Scope (e.g. *.example.com)")
def target_add(name, scope):
    """Add a new target"""
    out(api("POST", "/targets", json={"name": name, "scope": scope}))

@target.command("get")
@click.argument("target_id", type=int)
def target_get(target_id):
    """Get a target by ID"""
    out(api("GET", f"/targets/{target_id}"))

@target.command("summary")
@click.argument("target_id", type=int)
def target_summary(target_id):
    """Get full target summary (target + note + subdomains + findings + alerts)"""
    out(api("GET", f"/targets/{target_id}/summary"))

@target.command("delete")
@click.argument("target_id", type=int)
def target_delete(target_id):
    """Delete a target and all its data"""
    api("DELETE", f"/targets/{target_id}")
    click.echo(f"Target {target_id} deleted.")


# ─────────────────────────────────────────────────────────────────────────────
# note
# ─────────────────────────────────────────────────────────────────────────────
@cli.group()
def note():
    """Manage target/subdomain notes"""
    pass

@note.command("get")
@click.argument("target_id", type=int)
@click.option("--sub-id", type=int, default=None, help="Subdomain ID for sub-level note")
def note_get(target_id, sub_id):
    """Get a note for a target (or subdomain)"""
    path = f"/targets/{target_id}/note"
    if sub_id:
        path += f"?subdomain_id={sub_id}"
    result = api("GET", path)
    click.echo(result.get("content", ""))

@note.command("set")
@click.argument("target_id", type=int)
@click.argument("content")
@click.option("--sub-id", type=int, default=None, help="Subdomain ID for sub-level note")
def note_set(target_id, content, sub_id):
    """Set/replace a note for a target (or subdomain)"""
    body = {"content": content}
    if sub_id:
        body["subdomain_id"] = sub_id
    out(api("PUT", f"/targets/{target_id}/note", json=body))

@note.command("append")
@click.argument("target_id", type=int)
@click.argument("text")
@click.option("--sub-id", type=int, default=None)
def note_append(target_id, text, sub_id):
    """Append text to an existing note (adds newline separator)"""
    path = f"/targets/{target_id}/note"
    if sub_id:
        path += f"?subdomain_id={sub_id}"
    existing = api("GET", path).get("content", "")
    new_content = (existing.rstrip() + "\n\n" + text).strip()
    body = {"content": new_content}
    if sub_id:
        body["subdomain_id"] = sub_id
    out(api("PUT", f"/targets/{target_id}/note", json=body))


# ─────────────────────────────────────────────────────────────────────────────
# sub (subdomains)
# ─────────────────────────────────────────────────────────────────────────────
@cli.group()
def sub():
    """Manage subdomains/assets"""
    pass

@sub.command("list")
@click.argument("target_id", type=int)
def sub_list(target_id):
    """List all subdomains for a target"""
    out(api("GET", f"/targets/{target_id}/subdomains"))

@sub.command("add")
@click.argument("target_id", type=int)
@click.argument("url")
@click.option("--status-code", type=int, default=None)
def sub_add(target_id, url, status_code):
    """Add a subdomain to a target"""
    body = {"url": url}
    if status_code is not None:
        body["status_code"] = status_code
    out(api("POST", f"/targets/{target_id}/subdomains", json=body))

@sub.command("update")
@click.argument("sub_id", type=int)
@click.option("--status-code", type=int, default=None)
@click.option("--notable/--not-notable", default=None, help="Flag or unflag as high interest")
def sub_update(sub_id, status_code, notable):
    """Update a subdomain's status code or notable flag"""
    body = {}
    if status_code is not None:
        body["status_code"] = status_code
    if notable is not None:
        body["is_notable"] = notable
    out(api("PUT", f"/subdomains/{sub_id}", json=body))


# ─────────────────────────────────────────────────────────────────────────────
# finding
# ─────────────────────────────────────────────────────────────────────────────
@cli.group()
def finding():
    """Manage findings/leads"""
    pass

@finding.command("list")
@click.argument("target_id", type=int)
@click.option("--status", default=None, help="Filter: lead/suspicious/confirmed/reported")
def finding_list(target_id, status):
    """List findings for a target"""
    path = f"/targets/{target_id}/findings"
    if status:
        path += f"?status={status}"
    out(api("GET", path))

@finding.command("add")
@click.argument("target_id", type=int)
@click.argument("severity", type=click.Choice(["critical", "high", "medium", "low", "info"]))
@click.argument("title")
@click.option("--desc", default="", help="Description")
@click.option("--status", default="lead", type=click.Choice(["lead", "suspicious", "confirmed", "reported"]))
@click.option("--sub-id", type=int, default=None, help="Associated subdomain ID")
def finding_add(target_id, severity, title, desc, status, sub_id):
    """Add a finding/lead to a target"""
    body = {
        "severity": severity,
        "title": title,
        "description": desc,
        "status": status,
    }
    if sub_id:
        body["subdomain_id"] = sub_id
    out(api("POST", f"/targets/{target_id}/findings", json=body))

@finding.command("update")
@click.argument("finding_id", type=int)
@click.option("--severity", default=None)
@click.option("--title", default=None)
@click.option("--desc", default=None)
@click.option("--status", default=None)
def finding_update(finding_id, severity, title, desc, status):
    """Update a finding"""
    body = {}
    for key, val in (("severity", severity), ("title", title), ("description", desc), ("status", status)):
        if val is not None:
            body[key] = val
    out(api("PUT", f"/findings/{finding_id}", json=body))


# ─────────────────────────────────────────────────────────────────────────────
# alert
# ─────────────────────────────────────────────────────────────────────────────
@cli.group()
def alert():
    """Manage alerts"""
    pass

@alert.command("list")
@click.option("--target-id", type=int, default=None)
@click.option("--unread", is_flag=True, default=False)
def alert_list(target_id, unread):
    """List alerts (optionally filtered by target or unread)"""
    params = []
    if unread:
        params.append("unread=true")
    if target_id:
        params.append(f"target_id={target_id}")
    path = "/alerts"
    if params:
        path += "?" + "&".join(params)
    out(api("GET", path))

@alert.command("add")
@click.argument("target_id", type=int)
@click.argument("type_", metavar="TYPE")
@click.argument("message")
@click.option("--sub-id", type=int, default=None)
def alert_add(target_id, type_, message, sub_id):
    """Add an alert for a target"""
    body = {"type": type_, "message": message}
    if sub_id:
        body["subdomain_id"] = sub_id
    out(api("POST", f"/targets/{target_id}/alerts", json=body))

@alert.command("ack")
@click.argument("alert_id", type=int)
def alert_ack(alert_id):
    """Mark an alert as read"""
    out(api("PUT", f"/alerts/{alert_id}/read"))

@alert.command("notable")
@click.argument("alert_id", type=int)
def alert_notable(alert_id):
    """Mark an alert as notable (high priority)"""
    out(api("PUT", f"/alerts/{alert_id}/notable"))


# ─────────────────────────────────────────────────────────────────────────────
# session
# ─────────────────────────────────────────────────────────────────────────────
@cli.group()
def session():
    """Manage hunting sessions"""
    pass

@session.command("list")
@click.argument("target_id", type=int)
def session_list(target_id):
    """List sessions for a target"""
    out(api("GET", f"/targets/{target_id}/sessions"))

@session.command("create")
@click.argument("target_id", type=int)
@click.argument("name")
def session_create(target_id, name):
    """Create a new hunting session"""
    out(api("POST", f"/targets/{target_id}/sessions", json={"name": name}))


# ─────────────────────────────────────────────────────────────────────────────
# serve / status
# ─────────────────────────────────────────────────────────────────────────────
@cli.command()
@click.option("--host", default="127.0.0.1", show_default=True,
              help="Bind address. Ledger has no auth — keep it on loopback.")
@click.option("--port", type=int, default=8000, show_default=True)
@click.option("--reload", is_flag=True, help="Auto-reload on code changes (development).")
def serve(host, port, reload):
    """Start the Ledger API + dashboard (foreground)."""
    import uvicorn

    if host not in ("127.0.0.1", "localhost", "::1"):
        click.echo(f"[WARN] Binding to {host}: Ledger has no authentication.", err=True)
    click.echo(f"[ledger] v{__version__}  data: {db_path()}")
    click.echo(f"[ledger] Dashboard: http://127.0.0.1:{port}/ui/   Docs: http://127.0.0.1:{port}/docs")
    uvicorn.run("ledger.api:app", host=host, port=port, reload=reload, log_level="info")


@cli.command()
def status():
    """Check that the Ledger API is reachable."""
    out(api("GET", "/health"))


# ─────────────────────────────────────────────────────────────────────────────
# db (offline: operates on the SQLite file directly, server may be stopped)
# ─────────────────────────────────────────────────────────────────────────────
@cli.group()
def db():
    """Database utilities (path, backup, import)"""
    pass

@db.command("path")
def db_path_cmd():
    """Print where the database file lives."""
    click.echo(db_path())

@db.command("backup")
@click.argument("dest", type=click.Path(dir_okay=False, path_type=Path), required=False)
def db_backup(dest):
    """Safe online backup of the database (default: ./ledger-backup.db)."""
    src = db_path()
    if not src.exists():
        click.echo(f"[ERROR] No database at {src}", err=True)
        sys.exit(1)
    dest = dest or Path("ledger-backup.db")
    _sqlite_copy(src, dest)
    click.echo(f"Backed up {src} -> {dest}")

@db.command("import")
@click.argument("source", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--force", is_flag=True, help="Overwrite an existing non-empty database.")
def db_import(source, force):
    """Import a pre-2.0 database (e.g. db/bb_mapper.db from the Windows version)."""
    dest = db_path()
    if dest.exists() and not force:
        with sqlite3.connect(str(dest)) as c:
            try:
                n = c.execute("SELECT COUNT(*) FROM targets").fetchone()[0]
            except sqlite3.DatabaseError:
                n = 0
        if n:
            click.echo(f"[ERROR] {dest} already has {n} target(s). Use --force to overwrite.", err=True)
            sys.exit(1)
    _sqlite_copy(source, dest)
    click.echo(f"Imported {source} -> {dest}")


def _sqlite_copy(src: Path, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    s = sqlite3.connect(str(src))
    d = sqlite3.connect(str(dest))
    try:
        s.backup(d)
    finally:
        d.close()
        s.close()


# ─────────────────────────────────────────────────────────────────────────────
# skill install
# ─────────────────────────────────────────────────────────────────────────────
@cli.command("install-skill")
@click.option("--agent", type=click.Choice(["claude", "antigravity", "both"]), default="claude", show_default=True)
@click.option("--dir", "target_dir", type=click.Path(file_okay=False, path_type=Path), default=None,
              help="Custom skills directory (overrides --agent).")
def install_skill(agent, target_dir):
    """Copy the bundled agent skills into your agent's skills folder."""
    bundled = Path(__file__).parent / "skills"
    if not bundled.exists():
        click.echo("[ERROR] Skills not bundled in this install.", err=True)
        sys.exit(1)
    home = Path.home()
    dests = [target_dir] if target_dir else []
    if not target_dir:
        if agent in ("claude", "both"):
            dests.append(home / ".claude" / "skills")
        if agent in ("antigravity", "both"):
            dests.append(home / ".gemini" / "config" / "skills")
    failed = False
    for dest in dests:
        try:
            for skill in sorted(p for p in bundled.iterdir() if p.is_dir()):
                shutil.copytree(skill, dest / skill.name, dirs_exist_ok=True,
                                copy_function=_copy_overwrite)
            click.echo(f"Installed skills -> {dest}")
        except (OSError, shutil.Error) as e:
            failed = True
            click.echo(f"[ERROR] Could not write skills to {dest}: {e}", err=True)
            click.echo("  Close Claude Code / your editor if it has the skill open, or remove the old "
                       "folder and retry:", err=True)
            click.echo(f"  rmdir /s /q \"{dest / 'ledger'}\"   (Windows)   rm -rf '{dest / 'ledger'}'   (Linux/macOS)",
                       err=True)
    if failed:
        sys.exit(1)


def _copy_overwrite(src, dst):
    """copy2, but clear a read-only flag on an existing destination first (common on Windows)."""
    try:
        shutil.copy2(src, dst)
    except PermissionError:
        if os.path.exists(dst):
            os.chmod(dst, stat.S_IWRITE | stat.S_IREAD)
            shutil.copy2(src, dst)
        else:
            raise


def main():
    cli()


if __name__ == "__main__":
    main()
