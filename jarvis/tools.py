"""Small allowlisted Windows tools. No model-generated shell commands."""
from __future__ import annotations

import shutil
import subprocess
import webbrowser
from urllib.parse import urlparse


class ToolPermissionError(PermissionError):
    pass


APPROVED_APPLICATIONS = {
    "notepad": ("notepad.exe",),
    "calculator": ("calc.exe",),
    "paint": ("mspaint.exe",),
    "vscode": ("code",),
}


def open_application(name: str) -> str:
    """Launch one of the explicitly allowlisted applications."""
    key = name.strip().lower()
    if key not in APPROVED_APPLICATIONS:
        raise ToolPermissionError(f"Application is not allowlisted: {name}")

    command = APPROVED_APPLICATIONS[key]
    executable = shutil.which(command[0])
    if executable is None:
        raise FileNotFoundError(
            f"{key} was not found. Install it or configure its executable path."
        )
    subprocess.Popen([executable, *command[1:]], shell=False)
    return f"Launched {key}."


def open_website(url: str) -> str:
    """Open an HTTP(S) URL after validating its scheme and hostname."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise ValueError("Only complete HTTP or HTTPS website URLs are allowed.")
    webbrowser.open(url.strip(), new=2)
    return f"Opened {parsed.hostname} in your default browser."
