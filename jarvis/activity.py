"""Privacy-conscious local audit log for JARVIS tool executions."""
from __future__ import annotations
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

def _database_path() -> Path:
    root = Path.home() / "AppData" / "Local" / "JARVIS AI"
    root.mkdir(parents=True, exist_ok=True)
    return root / "activity.sqlite3"

def _connect():
    db = sqlite3.connect(_database_path(), timeout=10)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("""CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        tool TEXT NOT NULL,
        status TEXT NOT NULL,
        target TEXT NOT NULL,
        summary TEXT NOT NULL
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS idx_events_created ON events(id DESC)")
    return db

def _safe_target(arguments: dict[str, Any]) -> str:
    # Never persist typed text, field values, file contents, tokens, or query strings.
    allowed = ("name", "title", "window_title", "control_name", "label", "relative_path", "task", "x", "y", "amount")
    safe = {key: arguments[key] for key in allowed if key in arguments and isinstance(arguments[key], (str, int, float))}
    if isinstance(arguments.get("url"), str):
        from urllib.parse import urlsplit
        parsed = urlsplit(arguments["url"])
        safe["url"] = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    return json.dumps(safe, ensure_ascii=True)[:1000]

def record(tool: str, arguments: dict[str, Any], status: str, summary: str = "") -> None:
    with _connect() as db:
        db.execute("INSERT INTO events(created_at,tool,status,target,summary) VALUES(?,?,?,?,?)",
                   (datetime.now(timezone.utc).isoformat(), str(tool)[:100], str(status)[:30],
                    _safe_target(arguments), str(summary)[:500]))

def recent(limit: int = 50) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), 200))
    with _connect() as db:
        rows = db.execute("SELECT id,created_at,tool,status,target,summary FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [{"id": r[0], "created_at": r[1], "tool": r[2], "status": r[3],
             "target": json.loads(r[4]), "summary": r[5]} for r in rows]
