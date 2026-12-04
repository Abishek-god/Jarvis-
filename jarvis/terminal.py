"""Finite, allowlisted developer diagnostics; never accepts arbitrary shell text."""
from __future__ import annotations
import subprocess
import sys
from pathlib import Path

def run_task(task: str) -> dict:
    root = Path(__file__).resolve().parents[1]
    commands = {
        "workspace_info": [sys.executable, "--version"],
        "python_version": [sys.executable, "--version"],
        "git_status": ["git", "status", "--short", "--branch"],
        "run_tests": [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        "compile_project": [sys.executable, "-m", "compileall", "-q", "main.py", "jarvis", "tests"],
    }
    if task not in commands:
        raise PermissionError("Only workspace_info, python_version, git_status, run_tests, and compile_project are allowed.")
    result = subprocess.run(commands[task], cwd=root, capture_output=True, text=True,
                            timeout=120, shell=False, check=False)
    return {"task": task, "returncode": result.returncode,
            "stdout": result.stdout[-12000:], "stderr": result.stderr[-6000:]}
