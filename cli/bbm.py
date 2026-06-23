#!/usr/bin/env python3
"""
bbm — Bug Bounty Mapper CLI
Usage: python cli/bbm.py <command> [args]
API defaults to http://localhost:8000 (override with BBM_API env var)
"""

import click
import httpx
import json
import os
import sys

API = os.environ.get("BBM_API", "http://localhost:8000")


def api(method: str, path: str, **kwargs):
    """Make an API call and return parsed JSON. Exits on error."""
    url = f"{API}{path}"
    try:
        r = httpx.request(method, url, timeout=10, **kwargs)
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
    except httpx.ConnectError:
        click.echo(f"[ERROR] Cannot connect to BB-Mapper at {API}", err=True)
        click.echo("  Run: mapper.bat  (or: uvicorn api.main:app --port 8000 --reload)", err=True)
        sys.exit(1)


def out(data):
    """Pretty-print JSON output"""
    click.echo(json.dumps(data, indent=2, default=str))


# ─────────────────────────────────────────────────────────────────────────────
# CLI root
# ─────────────────────────────────────────────────────────────────────────────
@click.group()
def cli():
    """BB-Mapper CLI — manage your bug bounty recon data"""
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
    if status_code:
        body["status_code"] = status_code
    out(api("POST", f"/targets/{target_id}/subdomains", json=body))

@sub.command("update")
@click.argument("sub_id", type=int)
@click.option("--status-code", type=int, default=None)
@click.option("--notable", is_flag=True, default=False)
def sub_update(sub_id, status_code, notable):
    """Update a subdomain's status code or notable flag"""
    body = {}
    if status_code is not None:
        body["status_code"] = status_code
    if notable:
        body["is_notable"] = True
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
    if severity: body["severity"] = severity
    if title: body["title"] = title
    if desc: body["description"] = desc
    if status: body["status"] = status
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


if __name__ == "__main__":
    cli()
