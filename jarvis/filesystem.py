"""Workspace-scoped file tools. No delete operation and no path escape."""
from __future__ import annotations
import os
from pathlib import Path

MAX_BYTES = 1_000_000
TEXT_SUFFIXES = {".txt", ".md", ".py", ".js", ".ts", ".tsx", ".jsx", ".json", ".yaml", ".yml", ".toml", ".ini", ".csv", ".html", ".css", ".xml", ".log"}
BLOCKED_PARTS = {".git", ".venv", "venv", "__pycache__", "node_modules", "AppData", "Windows", "Program Files"}

def workspace_root() -> Path:
    configured = os.getenv("JARVIS_WORKSPACE", "").strip()
    root = Path(configured).expanduser() if configured else Path.home() / "Documents" / "JARVIS Workspace"
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()

def _resolve(relative_path: str) -> Path:
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("A workspace-relative path is required.")
    candidate = (workspace_root() / relative_path).resolve()
    root = workspace_root()
    if candidate != root and root not in candidate.parents:
        raise PermissionError("Path escapes the JARVIS workspace.")
    if any(part in BLOCKED_PARTS for part in candidate.parts):
        raise PermissionError("This protected path is not accessible.")
    return candidate

def list_files(relative_path: str = ".") -> dict:
    folder = _resolve(relative_path)
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError("Workspace folder does not exist.")
    entries = []
    for item in sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:200]:
        entries.append({"name": item.name, "type": "directory" if item.is_dir() else "file",
                        "size": item.stat().st_size if item.is_file() else None})
    return {"workspace": str(workspace_root()), "path": relative_path, "entries": entries}

def read_file(relative_path: str) -> dict:
    path = _resolve(relative_path)
    if path.suffix.lower() not in TEXT_SUFFIXES:
        raise PermissionError("Only approved text/code file types can be read.")
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("File is missing or exceeds the 1 MB limit.")
    return {"path": relative_path, "content": path.read_text(encoding="utf-8"), "bytes": path.stat().st_size}

def write_file(relative_path: str, content: str) -> dict:
    path = _resolve(relative_path)
    if path.suffix.lower() not in TEXT_SUFFIXES:
        raise PermissionError("Only approved text/code file types can be created or edited.")
    if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Content must be text no larger than 1 MB.")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not path.is_file():
        raise ValueError("Target is not a regular file.")
    path.write_text(content, encoding="utf-8")
    return {"status": "written", "path": relative_path, "bytes": path.stat().st_size}

def make_directory(relative_path: str) -> dict:
    path = _resolve(relative_path)
    path.mkdir(parents=True, exist_ok=True)
    return {"status": "directory_ready", "path": relative_path}
