"""Persistent SQLite task plans with explicit verification before completion."""
from __future__ import annotations
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

def _path() -> Path:
    root = Path.home() / "AppData" / "Local" / "JARVIS AI"
    root.mkdir(parents=True, exist_ok=True)
    return root / "activity.sqlite3"

def _connect():
    db = sqlite3.connect(_path(), timeout=10)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("""CREATE TABLE IF NOT EXISTS task_plans (
        task_id TEXT PRIMARY KEY, goal TEXT NOT NULL, created_at TEXT NOT NULL,
        status TEXT NOT NULL, steps_json TEXT NOT NULL
    )""")
    return db

def create_plan(goal: str, steps: list[str]) -> dict:
    if not isinstance(goal, str) or not goal.strip() or len(goal) > 1000:
        raise ValueError("Provide a concise task goal.")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 12 or any(not isinstance(s, str) or not s.strip() or len(s) > 300 for s in steps):
        raise ValueError("A plan must contain 1–12 concise steps.")
    task_id = str(uuid4())
    created = datetime.now(timezone.utc).isoformat()
    records = [{"description": s.strip(), "status": "pending", "result": None,
                "verified": False, "verification": None} for s in steps]
    with _connect() as db:
        db.execute("INSERT INTO task_plans VALUES(?,?,?,?,?)",
                   (task_id, goal.strip(), created, "planned", json.dumps(records)))
    return get_plan(task_id)

def update_step(task_id: str, step_number: int, status: str, result: str = "",
                verified: bool = False, verification: str = "") -> dict:
    if status not in {"completed", "blocked", "failed"}:
        raise ValueError("Step status must be completed, blocked, or failed.")
    if status == "completed" and (verified is not True or not isinstance(verification, str) or not verification.strip()):
        raise PermissionError("A step cannot be marked completed without explicit verification evidence.")
    with _connect() as db:
        row = db.execute("SELECT steps_json FROM task_plans WHERE task_id=?", (task_id,)).fetchone()
        if row is None:
            raise ValueError("Unknown task ID.")
        steps = json.loads(row[0])
        if not isinstance(step_number, int) or not 1 <= step_number <= len(steps):
            raise ValueError("Unknown task step.")
        steps[step_number - 1].update(status=status, result=str(result)[:1000],
                                      verified=bool(verified), verification=str(verification)[:1000] if verified else None)
        overall = "blocked" if any(s["status"] == "blocked" for s in steps) else (
            "failed" if any(s["status"] == "failed" for s in steps) else (
                "completed" if all(s["status"] == "completed" and s["verified"] for s in steps) else "in_progress"))
        db.execute("UPDATE task_plans SET steps_json=?,status=? WHERE task_id=?",
                   (json.dumps(steps), overall, task_id))
    return get_plan(task_id)

def get_plan(task_id: str) -> dict:
    with _connect() as db:
        row = db.execute("SELECT task_id,goal,created_at,status,steps_json FROM task_plans WHERE task_id=?", (task_id,)).fetchone()
    if row is None:
        raise ValueError("Unknown task ID.")
    return {"task_id": row[0], "goal": row[1], "created_at": row[2],
            "status": row[3], "steps": json.loads(row[4])}

def recent_plans(limit: int = 20) -> list[dict]:
    limit = max(1, min(int(limit), 100))
    with _connect() as db:
        ids = [r[0] for r in db.execute("SELECT task_id FROM task_plans ORDER BY created_at DESC LIMIT ?", (limit,))]
    return [get_plan(task_id) for task_id in ids]
