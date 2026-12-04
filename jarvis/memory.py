"""Local SQLite conversation history for JARVIS AI."""
from __future__ import annotations
import sqlite3
from pathlib import Path
from typing import Iterable

class ConversationMemory:
    """Stores chat turns locally; no memory data is sent anywhere by this class."""
    def __init__(self, database_path: str | Path | None = None) -> None:
        if database_path is None:
            root = Path.home() / "AppData" / "Local" / "JARVIS AI"
            root.mkdir(parents=True, exist_ok=True)
            database_path = root / "memory.sqlite3"
        self.path = Path(database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_messages_id ON messages(id)")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        return db

    def add(self, role: str, content: str) -> None:
        if role not in {"user", "assistant"} or not content.strip():
            return
        with self._connect() as db:
            db.execute("INSERT INTO messages(role, content) VALUES (?, ?)", (role, content.strip()))

    def recent(self, limit: int = 24) -> list[dict[str, str]]:
        limit = max(1, min(int(limit), 100))
        with self._connect() as db:
            rows = db.execute(
                "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{"role": role, "content": content} for role, content in reversed(rows)]

    def clear(self) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM messages")
            db.execute("DELETE FROM sqlite_sequence WHERE name='messages'")
