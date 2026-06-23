"""
BB-Mapper API
Runs on http://localhost:8000
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List
import sqlite3
import os
from datetime import datetime
from pathlib import Path

# ── Config ──────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent
DB_PATH = BASE_DIR / "db" / "bb_mapper.db"
WEB_DIR = BASE_DIR / "web"

app = FastAPI(title="BB-Mapper", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Database ─────────────────────────────────────────────────────────────────
def get_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS targets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            scope TEXT DEFAULT '',
            global_context TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS subdomains (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_id INTEGER NOT NULL,
            url TEXT NOT NULL,
            status_code INTEGER,
            is_notable INTEGER DEFAULT 0,
            last_checked TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (target_id) REFERENCES targets(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_id INTEGER NOT NULL,
            subdomain_id INTEGER,
            severity TEXT NOT NULL DEFAULT 'info',
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            status TEXT DEFAULT 'lead',
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (target_id) REFERENCES targets(id) ON DELETE CASCADE,
            FOREIGN KEY (subdomain_id) REFERENCES subdomains(id)
        );

        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_id INTEGER NOT NULL,
            subdomain_id INTEGER,
            content TEXT DEFAULT '',
            updated_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (target_id) REFERENCES targets(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_id INTEGER NOT NULL,
            subdomain_id INTEGER,
            type TEXT NOT NULL DEFAULT 'info',
            message TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            is_notable INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (target_id) REFERENCES targets(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (target_id) REFERENCES targets(id) ON DELETE CASCADE
        );
    """)
    conn.commit()
    conn.close()


@app.on_event("startup")
def startup():
    init_db()


# ── Pydantic Models ───────────────────────────────────────────────────────────
class TargetCreate(BaseModel):
    name: str
    scope: Optional[str] = ""

class TargetUpdate(BaseModel):
    scope: Optional[str] = None
    global_context: Optional[str] = None

class NoteUpsert(BaseModel):
    content: str
    subdomain_id: Optional[int] = None

class SubdomainCreate(BaseModel):
    url: str
    status_code: Optional[int] = None

class SubdomainUpdate(BaseModel):
    status_code: Optional[int] = None
    is_notable: Optional[bool] = None

class FindingCreate(BaseModel):
    severity: str = "info"
    title: str
    description: Optional[str] = ""
    status: Optional[str] = "lead"
    subdomain_id: Optional[int] = None

class FindingUpdate(BaseModel):
    severity: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None

class AlertCreate(BaseModel):
    type: str = "info"
    message: str
    subdomain_id: Optional[int] = None

class SessionCreate(BaseModel):
    name: str


# ── Helpers ───────────────────────────────────────────────────────────────────
def row_to_dict(row):
    return dict(row) if row else None

def rows_to_list(rows):
    return [dict(r) for r in rows]


# ── Targets ───────────────────────────────────────────────────────────────────
@app.get("/targets")
def list_targets():
    conn = get_db()
    rows = conn.execute("SELECT * FROM targets ORDER BY updated_at DESC").fetchall()
    conn.close()
    return rows_to_list(rows)

@app.post("/targets", status_code=201)
def create_target(body: TargetCreate):
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO targets (name, scope) VALUES (?, ?)",
            (body.name, body.scope)
        )
        conn.commit()
        row = conn.execute("SELECT * FROM targets WHERE id = ?", (cur.lastrowid,)).fetchone()
        conn.close()
        return row_to_dict(row)
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(400, f"Target '{body.name}' already exists")

@app.get("/targets/{target_id}")
def get_target(target_id: int):
    conn = get_db()
    row = conn.execute("SELECT * FROM targets WHERE id = ?", (target_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Target not found")
    return row_to_dict(row)

@app.put("/targets/{target_id}")
def update_target(target_id: int, body: TargetUpdate):
    conn = get_db()
    fields, vals = [], []
    if body.scope is not None:
        fields.append("scope = ?"); vals.append(body.scope)
    if body.global_context is not None:
        fields.append("global_context = ?"); vals.append(body.global_context)
    if not fields:
        conn.close()
        raise HTTPException(400, "Nothing to update")
    fields.append("updated_at = datetime('now')")
    vals.append(target_id)
    conn.execute(f"UPDATE targets SET {', '.join(fields)} WHERE id = ?", vals)
    conn.commit()
    row = conn.execute("SELECT * FROM targets WHERE id = ?", (target_id,)).fetchone()
    conn.close()
    return row_to_dict(row)

@app.delete("/targets/{target_id}", status_code=204)
def delete_target(target_id: int):
    conn = get_db()
    conn.execute("DELETE FROM targets WHERE id = ?", (target_id,))
    conn.commit()
    conn.close()


# ── Notes ─────────────────────────────────────────────────────────────────────
@app.get("/targets/{target_id}/note")
def get_note(target_id: int, subdomain_id: Optional[int] = None):
    conn = get_db()
    if subdomain_id:
        row = conn.execute(
            "SELECT * FROM notes WHERE target_id = ? AND subdomain_id = ?",
            (target_id, subdomain_id)
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM notes WHERE target_id = ? AND subdomain_id IS NULL",
            (target_id,)
        ).fetchone()
    conn.close()
    return row_to_dict(row) or {"content": "", "target_id": target_id}

@app.put("/targets/{target_id}/note")
def upsert_note(target_id: int, body: NoteUpsert):
    conn = get_db()
    if body.subdomain_id:
        existing = conn.execute(
            "SELECT id FROM notes WHERE target_id = ? AND subdomain_id = ?",
            (target_id, body.subdomain_id)
        ).fetchone()
    else:
        existing = conn.execute(
            "SELECT id FROM notes WHERE target_id = ? AND subdomain_id IS NULL",
            (target_id,)
        ).fetchone()

    if existing:
        conn.execute(
            "UPDATE notes SET content = ?, updated_at = datetime('now') WHERE id = ?",
            (body.content, existing["id"])
        )
    else:
        conn.execute(
            "INSERT INTO notes (target_id, subdomain_id, content) VALUES (?, ?, ?)",
            (target_id, body.subdomain_id, body.content)
        )
    conn.commit()
    conn.close()
    return {"status": "ok", "content": body.content}


# ── Subdomains ────────────────────────────────────────────────────────────────
@app.get("/targets/{target_id}/subdomains")
def list_subdomains(target_id: int):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM subdomains WHERE target_id = ? ORDER BY created_at DESC",
        (target_id,)
    ).fetchall()
    conn.close()
    return rows_to_list(rows)

@app.post("/targets/{target_id}/subdomains", status_code=201)
def add_subdomain(target_id: int, body: SubdomainCreate):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO subdomains (target_id, url, status_code, last_checked) VALUES (?, ?, ?, datetime('now'))",
        (target_id, body.url, body.status_code)
    )
    conn.commit()
    row = conn.execute("SELECT * FROM subdomains WHERE id = ?", (cur.lastrowid,)).fetchone()
    conn.close()
    return row_to_dict(row)

@app.put("/subdomains/{sub_id}")
def update_subdomain(sub_id: int, body: SubdomainUpdate):
    conn = get_db()
    fields, vals = [], []
    if body.status_code is not None:
        fields.append("status_code = ?"); vals.append(body.status_code)
    if body.is_notable is not None:
        fields.append("is_notable = ?"); vals.append(1 if body.is_notable else 0)
    fields.append("last_checked = datetime('now')")
    vals.append(sub_id)
    conn.execute(f"UPDATE subdomains SET {', '.join(fields)} WHERE id = ?", vals)
    conn.commit()
    row = conn.execute("SELECT * FROM subdomains WHERE id = ?", (sub_id,)).fetchone()
    conn.close()
    return row_to_dict(row)


# ── Findings ──────────────────────────────────────────────────────────────────
@app.get("/targets/{target_id}/findings")
def list_findings(target_id: int, status: Optional[str] = None):
    conn = get_db()
    if status:
        rows = conn.execute(
            "SELECT * FROM findings WHERE target_id = ? AND status = ? ORDER BY created_at DESC",
            (target_id, status)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM findings WHERE target_id = ? ORDER BY created_at DESC",
            (target_id,)
        ).fetchall()
    conn.close()
    return rows_to_list(rows)

@app.post("/targets/{target_id}/findings", status_code=201)
def add_finding(target_id: int, body: FindingCreate):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO findings (target_id, subdomain_id, severity, title, description, status) VALUES (?, ?, ?, ?, ?, ?)",
        (target_id, body.subdomain_id, body.severity, body.title, body.description, body.status)
    )
    conn.commit()
    row = conn.execute("SELECT * FROM findings WHERE id = ?", (cur.lastrowid,)).fetchone()
    conn.close()
    return row_to_dict(row)

@app.put("/findings/{finding_id}")
def update_finding(finding_id: int, body: FindingUpdate):
    conn = get_db()
    fields, vals = [], []
    if body.severity is not None:
        fields.append("severity = ?"); vals.append(body.severity)
    if body.title is not None:
        fields.append("title = ?"); vals.append(body.title)
    if body.description is not None:
        fields.append("description = ?"); vals.append(body.description)
    if body.status is not None:
        fields.append("status = ?"); vals.append(body.status)
    if not fields:
        conn.close()
        raise HTTPException(400, "Nothing to update")
    fields.append("updated_at = datetime('now')")
    vals.append(finding_id)
    conn.execute(f"UPDATE findings SET {', '.join(fields)} WHERE id = ?", vals)
    conn.commit()
    row = conn.execute("SELECT * FROM findings WHERE id = ?", (finding_id,)).fetchone()
    conn.close()
    return row_to_dict(row)


# ── Alerts ────────────────────────────────────────────────────────────────────
@app.get("/alerts")
def list_all_alerts(unread: bool = False, target_id: Optional[int] = None):
    conn = get_db()
    query = "SELECT * FROM alerts WHERE 1=1"
    params = []
    if unread:
        query += " AND is_read = 0"
    if target_id:
        query += " AND target_id = ?"
        params.append(target_id)
    query += " ORDER BY created_at DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return rows_to_list(rows)

@app.post("/targets/{target_id}/alerts", status_code=201)
def add_alert(target_id: int, body: AlertCreate):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO alerts (target_id, subdomain_id, type, message) VALUES (?, ?, ?, ?)",
        (target_id, body.subdomain_id, body.type, body.message)
    )
    conn.commit()
    row = conn.execute("SELECT * FROM alerts WHERE id = ?", (cur.lastrowid,)).fetchone()
    conn.close()
    return row_to_dict(row)

@app.put("/alerts/{alert_id}/read")
def mark_alert_read(alert_id: int):
    conn = get_db()
    conn.execute("UPDATE alerts SET is_read = 1 WHERE id = ?", (alert_id,))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.put("/alerts/{alert_id}/notable")
def mark_alert_notable(alert_id: int):
    conn = get_db()
    conn.execute("UPDATE alerts SET is_notable = 1 WHERE id = ?", (alert_id,))
    conn.commit()
    conn.close()
    return {"status": "ok"}


# ── Sessions ──────────────────────────────────────────────────────────────────
@app.get("/targets/{target_id}/sessions")
def list_sessions(target_id: int):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM sessions WHERE target_id = ? ORDER BY created_at DESC",
        (target_id,)
    ).fetchall()
    conn.close()
    return rows_to_list(rows)

@app.post("/targets/{target_id}/sessions", status_code=201)
def create_session(target_id: int, body: SessionCreate):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO sessions (target_id, name) VALUES (?, ?)",
        (target_id, body.name)
    )
    conn.commit()
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (cur.lastrowid,)).fetchone()
    conn.close()
    return row_to_dict(row)


# ── Summary ───────────────────────────────────────────────────────────────────
@app.get("/targets/{target_id}/summary")
def get_summary(target_id: int):
    """Full target context dump — used by braindump agent"""
    conn = get_db()
    target = row_to_dict(conn.execute("SELECT * FROM targets WHERE id = ?", (target_id,)).fetchone())
    if not target:
        conn.close()
        raise HTTPException(404, "Target not found")
    note = row_to_dict(conn.execute(
        "SELECT content FROM notes WHERE target_id = ? AND subdomain_id IS NULL", (target_id,)
    ).fetchone())
    subdomains = rows_to_list(conn.execute(
        "SELECT * FROM subdomains WHERE target_id = ? ORDER BY is_notable DESC", (target_id,)
    ).fetchall())
    findings = rows_to_list(conn.execute(
        "SELECT * FROM findings WHERE target_id = ? ORDER BY created_at DESC", (target_id,)
    ).fetchall())
    alerts = rows_to_list(conn.execute(
        "SELECT * FROM alerts WHERE target_id = ? AND is_read = 0 ORDER BY created_at DESC", (target_id,)
    ).fetchall())
    conn.close()
    return {
        "target": target,
        "note": note["content"] if note else "",
        "subdomains": subdomains,
        "findings": findings,
        "unread_alerts": alerts,
    }


# ── Static web UI ─────────────────────────────────────────────────────────────
if WEB_DIR.exists():
    app.mount("/ui", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

@app.get("/")
def root():
    return {"status": "BB-Mapper running", "ui": "http://localhost:8000/ui", "docs": "http://localhost:8000/docs"}
