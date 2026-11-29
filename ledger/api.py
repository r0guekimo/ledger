"""Ledger API — FastAPI + SQLite. Default: http://127.0.0.1:8000"""
import sqlite3
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__
from .paths import db_path, web_dir

SCHEMA = """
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
    FOREIGN KEY (subdomain_id) REFERENCES subdomains(id) ON DELETE SET NULL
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
"""


def connect(path=None) -> sqlite3.Connection:
    path = path or db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db():
    conn = connect()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def get_conn():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@asynccontextmanager
async def lifespan(_app):
    init_db()
    yield


app = FastAPI(title="Ledger", version=__version__, lifespan=lifespan)

# Local-only tool: reject foreign Host headers (blocks DNS-rebinding) and send
# no CORS headers, so other websites in your browser cannot read your recon data.
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["localhost", "127.0.0.1", "[::1]", "::1", "testserver"],
)

DB = Depends(get_conn)


# ── Models ──────────────────────────────────────────────────────────────────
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


# ── Helpers ─────────────────────────────────────────────────────────────────
def one(conn, sql, params=()):
    row = conn.execute(sql, params).fetchone()
    return dict(row) if row else None

def many(conn, sql, params=()) -> List[dict]:
    return [dict(r) for r in conn.execute(sql, params).fetchall()]

def require_target(conn, target_id: int):
    if not one(conn, "SELECT id FROM targets WHERE id = ?", (target_id,)):
        raise HTTPException(404, "Target not found")

def require_row(conn, table: str, row_id: int, label: str):
    if not one(conn, f"SELECT id FROM {table} WHERE id = ?", (row_id,)):
        raise HTTPException(404, f"{label} not found")

def update_row(conn, table, row_id, label, fields: dict, touch="updated_at"):
    """UPDATE only the provided (non-None) fields; 404 if the row is missing."""
    require_row(conn, table, row_id, label)
    sets = {k: v for k, v in fields.items() if v is not None}
    if not sets and touch == "updated_at":
        raise HTTPException(400, "Nothing to update")
    cols = [f"{k} = ?" for k in sets]
    if touch:
        cols.append(f"{touch} = datetime('now')")
    conn.execute(f"UPDATE {table} SET {', '.join(cols)} WHERE id = ?", (*sets.values(), row_id))
    return one(conn, f"SELECT * FROM {table} WHERE id = ?", (row_id,))


# ── Meta ────────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "app": "ledger", "version": __version__, "db": str(db_path())}

@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/ui/")


# ── Targets ─────────────────────────────────────────────────────────────────
@app.get("/targets")
def list_targets(conn=DB):
    return many(conn, "SELECT * FROM targets ORDER BY updated_at DESC")

@app.post("/targets", status_code=201)
def create_target(body: TargetCreate, conn=DB):
    try:
        cur = conn.execute("INSERT INTO targets (name, scope) VALUES (?, ?)", (body.name, body.scope))
    except sqlite3.IntegrityError:
        raise HTTPException(400, f"Target '{body.name}' already exists")
    return one(conn, "SELECT * FROM targets WHERE id = ?", (cur.lastrowid,))

@app.get("/targets/{target_id}")
def get_target(target_id: int, conn=DB):
    row = one(conn, "SELECT * FROM targets WHERE id = ?", (target_id,))
    if not row:
        raise HTTPException(404, "Target not found")
    return row

@app.put("/targets/{target_id}")
def update_target(target_id: int, body: TargetUpdate, conn=DB):
    return update_row(conn, "targets", target_id, "Target",
                      {"scope": body.scope, "global_context": body.global_context})

@app.delete("/targets/{target_id}", status_code=204)
def delete_target(target_id: int, conn=DB):
    conn.execute("DELETE FROM targets WHERE id = ?", (target_id,))


# ── Notes ───────────────────────────────────────────────────────────────────
def _note_where(subdomain_id):
    return ("target_id = ? AND subdomain_id = ?", True) if subdomain_id else ("target_id = ? AND subdomain_id IS NULL", False)

@app.get("/targets/{target_id}/note")
def get_note(target_id: int, subdomain_id: Optional[int] = None, conn=DB):
    where, has_sub = _note_where(subdomain_id)
    params = (target_id, subdomain_id) if has_sub else (target_id,)
    return one(conn, f"SELECT * FROM notes WHERE {where}", params) or {"content": "", "target_id": target_id}

@app.put("/targets/{target_id}/note")
def upsert_note(target_id: int, body: NoteUpsert, conn=DB):
    require_target(conn, target_id)
    where, has_sub = _note_where(body.subdomain_id)
    params = (target_id, body.subdomain_id) if has_sub else (target_id,)
    existing = one(conn, f"SELECT id FROM notes WHERE {where}", params)
    if existing:
        conn.execute("UPDATE notes SET content = ?, updated_at = datetime('now') WHERE id = ?",
                     (body.content, existing["id"]))
    else:
        conn.execute("INSERT INTO notes (target_id, subdomain_id, content) VALUES (?, ?, ?)",
                     (target_id, body.subdomain_id, body.content))
    conn.execute("UPDATE targets SET updated_at = datetime('now') WHERE id = ?", (target_id,))
    return {"status": "ok", "content": body.content}


# ── Subdomains ──────────────────────────────────────────────────────────────
@app.get("/targets/{target_id}/subdomains")
def list_subdomains(target_id: int, conn=DB):
    return many(conn, "SELECT * FROM subdomains WHERE target_id = ? ORDER BY created_at DESC, id DESC", (target_id,))

@app.post("/targets/{target_id}/subdomains", status_code=201)
def add_subdomain(target_id: int, body: SubdomainCreate, conn=DB):
    require_target(conn, target_id)
    cur = conn.execute(
        "INSERT INTO subdomains (target_id, url, status_code, last_checked) VALUES (?, ?, ?, datetime('now'))",
        (target_id, body.url, body.status_code))
    return one(conn, "SELECT * FROM subdomains WHERE id = ?", (cur.lastrowid,))

@app.put("/subdomains/{sub_id}")
def update_subdomain(sub_id: int, body: SubdomainUpdate, conn=DB):
    notable = None if body.is_notable is None else int(body.is_notable)
    return update_row(conn, "subdomains", sub_id, "Subdomain",
                      {"status_code": body.status_code, "is_notable": notable}, touch="last_checked")


# ── Findings ────────────────────────────────────────────────────────────────
@app.get("/targets/{target_id}/findings")
def list_findings(target_id: int, status: Optional[str] = None, conn=DB):
    sql, params = "SELECT * FROM findings WHERE target_id = ?", [target_id]
    if status:
        sql += " AND status = ?"; params.append(status)
    return many(conn, sql + " ORDER BY created_at DESC, id DESC", params)

@app.post("/targets/{target_id}/findings", status_code=201)
def add_finding(target_id: int, body: FindingCreate, conn=DB):
    require_target(conn, target_id)
    cur = conn.execute(
        "INSERT INTO findings (target_id, subdomain_id, severity, title, description, status) VALUES (?, ?, ?, ?, ?, ?)",
        (target_id, body.subdomain_id, body.severity, body.title, body.description, body.status))
    return one(conn, "SELECT * FROM findings WHERE id = ?", (cur.lastrowid,))

@app.put("/findings/{finding_id}")
def update_finding(finding_id: int, body: FindingUpdate, conn=DB):
    return update_row(conn, "findings", finding_id, "Finding", body.model_dump())


# ── Alerts ──────────────────────────────────────────────────────────────────
@app.get("/alerts")
def list_alerts(unread: bool = False, target_id: Optional[int] = None, conn=DB):
    sql, params = "SELECT * FROM alerts WHERE 1=1", []
    if unread:
        sql += " AND is_read = 0"
    if target_id:
        sql += " AND target_id = ?"; params.append(target_id)
    return many(conn, sql + " ORDER BY created_at DESC, id DESC", params)

@app.post("/targets/{target_id}/alerts", status_code=201)
def add_alert(target_id: int, body: AlertCreate, conn=DB):
    require_target(conn, target_id)
    cur = conn.execute("INSERT INTO alerts (target_id, subdomain_id, type, message) VALUES (?, ?, ?, ?)",
                       (target_id, body.subdomain_id, body.type, body.message))
    return one(conn, "SELECT * FROM alerts WHERE id = ?", (cur.lastrowid,))

@app.put("/alerts/{alert_id}/read")
def mark_alert_read(alert_id: int, conn=DB):
    require_row(conn, "alerts", alert_id, "Alert")
    conn.execute("UPDATE alerts SET is_read = 1 WHERE id = ?", (alert_id,))
    return {"status": "ok"}

@app.put("/alerts/{alert_id}/notable")
def mark_alert_notable(alert_id: int, conn=DB):
    require_row(conn, "alerts", alert_id, "Alert")
    conn.execute("UPDATE alerts SET is_notable = 1 WHERE id = ?", (alert_id,))
    return {"status": "ok"}


# ── Sessions ────────────────────────────────────────────────────────────────
@app.get("/targets/{target_id}/sessions")
def list_sessions(target_id: int, conn=DB):
    return many(conn, "SELECT * FROM sessions WHERE target_id = ? ORDER BY created_at DESC, id DESC", (target_id,))

@app.post("/targets/{target_id}/sessions", status_code=201)
def create_session(target_id: int, body: SessionCreate, conn=DB):
    require_target(conn, target_id)
    cur = conn.execute("INSERT INTO sessions (target_id, name) VALUES (?, ?)", (target_id, body.name))
    return one(conn, "SELECT * FROM sessions WHERE id = ?", (cur.lastrowid,))


# ── Summary ─────────────────────────────────────────────────────────────────
@app.get("/targets/{target_id}/summary")
def get_summary(target_id: int, conn=DB):
    """Full target context dump — what an agent reads at the start of a session."""
    target = one(conn, "SELECT * FROM targets WHERE id = ?", (target_id,))
    if not target:
        raise HTTPException(404, "Target not found")
    note = one(conn, "SELECT content FROM notes WHERE target_id = ? AND subdomain_id IS NULL", (target_id,))
    return {
        "target": target,
        "note": note["content"] if note else "",
        "subdomains": many(conn, "SELECT * FROM subdomains WHERE target_id = ? ORDER BY is_notable DESC, id", (target_id,)),
        "findings": many(conn, "SELECT * FROM findings WHERE target_id = ? ORDER BY created_at DESC, id DESC", (target_id,)),
        "unread_alerts": many(conn, "SELECT * FROM alerts WHERE target_id = ? AND is_read = 0 ORDER BY created_at DESC, id DESC", (target_id,)),
    }


# ── Dashboard ───────────────────────────────────────────────────────────────
if web_dir().exists():
    app.mount("/ui", StaticFiles(directory=str(web_dir()), html=True), name="web")
