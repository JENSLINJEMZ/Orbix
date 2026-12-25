"""Local user notes and a short-lived inbox shared by MCP and the pet."""
from contextlib import closing, contextmanager
import json
import sqlite3
from uuid import uuid4

from .pet_assets import data_directory


@contextmanager
def database():
    folder = data_directory()
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder / "tasks.sqlite3", timeout=1)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA secure_delete=ON")
        db.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, body TEXT)")
        db.execute("""CREATE TABLE IF NOT EXISTS inbox (
            id TEXT PRIMARY KEY, owner TEXT, tool TEXT, body TEXT, mode TEXT,
            state TEXT DEFAULT 'pending', result TEXT, created INTEGER DEFAULT (unixepoch()))""")
        db.execute("DELETE FROM inbox WHERE created < unixepoch()-3600")
        yield db


def notes(body=None):
    with database() as db:
        if body is not None:
            if len(body) > 3000:
                raise ValueError("Limit saved memory to 3000 characters")
            db.execute("DELETE FROM notes")
            if body.strip():
                db.execute("INSERT INTO notes VALUES(1,?)", (body,))
        row = db.execute("SELECT body FROM notes WHERE id=1").fetchone()
        return row[0] if row else ""


def submit(owner, tool, body, mode):
    if not 1 <= len(body.strip()) <= 4000:
        raise ValueError("Request must contain 1–4000 characters")
    key = uuid4().hex
    with database() as db:
        if db.execute("SELECT count(*) FROM inbox").fetchone()[0] >= 100:
            raise ValueError("Inbox full")
        db.execute("INSERT INTO inbox(id,owner,tool,body,mode) VALUES(?,?,?,?,?)",
                   (key, owner, tool, body, mode))
    return key


def pending():
    with database() as db:
        return db.execute("SELECT * FROM inbox WHERE state='pending' ORDER BY rowid LIMIT 1").fetchone()


def update(key, states, state, result=None, owner=None):
    with database() as db:
        changed = db.execute("""UPDATE inbox SET state=?,result=?,body=CASE WHEN ? THEN body ELSE '' END
            WHERE id=? AND (? IS NULL OR owner=?) AND state IN ("""
            + ",".join("?" for _ in states) + ")",
            (state,json.dumps(result),state in ('pending','paused','review'),key,owner,owner,*states))
        return changed.rowcount == 1


def status(owner, key=None):
    with database() as db:
        rows = db.execute("""SELECT id,tool,mode,state,result FROM inbox
            WHERE owner=? AND (? IS NULL OR id=?) ORDER BY rowid DESC""", (owner,key,key))
        return [dict(row) | {"result":json.loads(row["result"] or "null")} for row in rows]


def active(key):
    with database() as db:
        row = db.execute("SELECT state FROM inbox WHERE id=?", (key,)).fetchone()
        return row and row[0] == "review"
