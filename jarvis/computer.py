"""Guarded Windows desktop controls for the JARVIS computer-use agent.

All actions are explicit UI operations. This module never executes shell commands.
"""
from __future__ import annotations

import base64
import io
import re
import time
from typing import Any

import pyautogui

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.18

MAX_TEXT_LENGTH = 4000
BLOCKED_KEYS = {"win", "winleft", "winright", "ctrl+alt+delete", "alt+f4"}
ALLOWED_KEYS = {
    "enter", "tab", "escape", "esc", "space", "backspace", "delete",
    "up", "down", "left", "right", "home", "end", "pageup", "pagedown",
    "ctrl", "shift", "alt", "ctrl+a", "ctrl+c", "ctrl+v", "ctrl+x",
    "ctrl+z", "ctrl+y", "ctrl+s", "ctrl+f", "ctrl+t", "ctrl+w",
    "ctrl+l", "ctrl+tab", "ctrl+shift+tab", "alt+tab",
}

def screenshot() -> dict[str, Any]:
    """Capture the current desktop and return a vision-compatible data URL."""
    image = pyautogui.screenshot()
    width, height = image.size
    image.thumbnail((1600, 1000))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=78)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return {
        "description": f"Desktop screenshot captured ({width}x{height}).",
        "image_url": f"data:image/jpeg;base64,{encoded}",
        "screen_width": width,
        "screen_height": height,
    }

def list_windows() -> dict[str, Any]:
    """List visible windows and their titles."""
    try:
        import pygetwindow
        windows = [
            {"title": w.title[:180], "active": bool(w.isActive)}
            for w in pygetwindow.getAllWindows()
            if w.title and w.width > 0 and w.height > 0
        ]
        return {"windows": windows[:40]}
    except Exception as exc:
        return {"error": f"Window listing unavailable: {exc}"}

def focus_window(title: str) -> dict[str, str]:
    """Focus a visible window by exact or unique partial title."""
    query = title.strip().lower()
    if not query or len(query) > 160:
        raise ValueError("Provide a short window title.")
    import pygetwindow
    matches = [w for w in pygetwindow.getAllWindows()
               if w.title and query in w.title.lower() and w.width > 0 and w.height > 0]
    if len(matches) != 1:
        raise ValueError(f"Expected one matching window; found {len(matches)}.")
    matches[0].activate()
    time.sleep(0.35)
    return {"status": "focused", "title": matches[0].title}

def click(x: int, y: int, button: str = "left", clicks: int = 1) -> dict[str, Any]:
    """Click a screen coordinate after strict bounds and parameter validation."""
    width, height = pyautogui.size()
    if not (0 <= int(x) < width and 0 <= int(y) < height):
        raise ValueError(f"Coordinates must be inside the {width}x{height} screen.")
    if button not in {"left", "right", "middle"} or clicks not in {1, 2}:
        raise ValueError("Only left/right/middle single-clicks or double-clicks are supported.")
    pyautogui.click(int(x), int(y), button=button, clicks=clicks)
    return {"status": "clicked", "x": int(x), "y": int(y), "button": button, "clicks": clicks}

def type_text(text: str) -> dict[str, str]:
    """Type literal text into the currently focused control."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Text must be a non-empty string.")
    if len(text) > MAX_TEXT_LENGTH:
        raise ValueError(f"Text is limited to {MAX_TEXT_LENGTH} characters per action.")
    pyautogui.write(text, interval=0.008)
    return {"status": "typed", "characters": str(len(text))}

def press_key(key: str) -> dict[str, str]:
    """Press a limited set of navigation and common editing shortcuts."""
    normalized = key.strip().lower().replace(" ", "")
    if normalized in BLOCKED_KEYS or normalized not in ALLOWED_KEYS:
        raise ValueError("That key or shortcut is not permitted.")
    keys = normalized.split("+")
    pyautogui.hotkey(*keys) if len(keys) > 1 else pyautogui.press(normalized)
    return {"status": "pressed", "key": normalized}

def scroll(amount: int, x: int | None = None, y: int | None = None) -> dict[str, str]:
    """Scroll a bounded amount at the current pointer or supplied screen point."""
    if not -8 <= int(amount) <= 8 or int(amount) == 0:
        raise ValueError("Scroll amount must be between -8 and 8, excluding zero.")
    if x is not None and y is not None:
        width, height = pyautogui.size()
        if not (0 <= int(x) < width and 0 <= int(y) < height):
            raise ValueError("Scroll coordinates are outside the screen.")
        pyautogui.moveTo(int(x), int(y), duration=0.1)
    pyautogui.scroll(int(amount))
    return {"status": "scrolled", "amount": str(amount)}
