"""Guarded Windows desktop controls for the JARVIS computer-use agent.

Coordinates returned to the model are screenshot pixels and are mapped to the
physical desktop resolution before an action is sent to Windows.
"""
from __future__ import annotations

import base64
import io
import threading
import time
from typing import Any

MAX_TEXT_LENGTH = 4000
MAX_SCREENSHOT_SIZE = (1600, 1000)
_BLOCKED_KEYS = {"win", "winleft", "winright", "ctrl+alt+delete", "alt+f4", "delete", "ctrl+x"}
_ALLOWED_KEYS = {
    "enter", "tab", "escape", "esc", "space", "backspace",
    "up", "down", "left", "right", "home", "end", "pageup", "pagedown",
    "ctrl", "shift", "alt", "ctrl+a", "ctrl+c", "ctrl+v",
    "ctrl+z", "ctrl+y", "ctrl+s", "ctrl+f", "ctrl+t",
    "ctrl+l", "ctrl+tab", "ctrl+shift+tab", "alt+tab",
}
_geometry_lock = threading.Lock()
_last_geometry: tuple[tuple[int, int], tuple[int, int]] | None = None


def _gui():
    """Import the desktop backend only when an actual Windows action is requested."""
    try:
        import pyautogui
    except Exception as exc:
        raise RuntimeError(f"Windows desktop control is unavailable: {exc}") from exc
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.18
    return pyautogui


def map_screenshot_point(
    x: int, y: int, screenshot_size: tuple[int, int], screen_size: tuple[int, int]
) -> tuple[int, int]:
    """Map a screenshot pixel to the corresponding physical screen pixel."""
    image_width, image_height = screenshot_size
    screen_width, screen_height = screen_size
    if image_width <= 0 or image_height <= 0 or screen_width <= 0 or screen_height <= 0:
        raise ValueError("Screen dimensions must be positive.")
    if not (0 <= int(x) < image_width and 0 <= int(y) < image_height):
        raise ValueError(f"Coordinates must be inside the {image_width}x{image_height} screenshot.")
    mapped_x = min(screen_width - 1, round(int(x) * screen_width / image_width))
    mapped_y = min(screen_height - 1, round(int(y) * screen_height / image_height))
    return mapped_x, mapped_y


def screenshot() -> dict[str, Any]:
    """Capture the desktop and return a vision-compatible image data URL."""
    global _last_geometry
    gui = _gui()
    image = gui.screenshot()
    screen_size = tuple(image.size)
    image.thumbnail(MAX_SCREENSHOT_SIZE)
    screenshot_size = tuple(image.size)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=78)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    with _geometry_lock:
        _last_geometry = (screenshot_size, screen_size)
    return {
        "description": (
            f"Desktop screenshot: {screenshot_size[0]}x{screenshot_size[1]} image pixels; "
            f"physical screen is {screen_size[0]}x{screen_size[1]} pixels. "
            "Mouse coordinates must use screenshot image pixels."
        ),
        "image_url": f"data:image/jpeg;base64,{encoded}",
        "screenshot_width": screenshot_size[0],
        "screenshot_height": screenshot_size[1],
        "screen_width": screen_size[0],
        "screen_height": screen_size[1],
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
    matches = [
        w for w in pygetwindow.getAllWindows()
        if w.title and query in w.title.lower() and w.width > 0 and w.height > 0
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one matching window; found {len(matches)}.")
    matches[0].activate()
    time.sleep(0.35)
    return {"status": "focused", "title": matches[0].title}


def _current_geometry() -> tuple[tuple[int, int], tuple[int, int]]:
    with _geometry_lock:
        geometry = _last_geometry
    if geometry is None:
        raise ValueError("Capture a fresh desktop screenshot before using coordinates.")
    screenshot_size, captured_screen_size = geometry
    current_screen_size = tuple(_gui().size())
    if current_screen_size != captured_screen_size:
        raise ValueError("Screen resolution changed. Capture a fresh screenshot and retry.")
    return screenshot_size, current_screen_size


def click(x: int, y: int, button: str = "left", clicks: int = 1) -> dict[str, Any]:
    """Click a screenshot coordinate after mapping and validating it."""
    if button not in {"left", "right", "middle"} or clicks not in {1, 2}:
        raise ValueError("Only left/right/middle single-clicks or double-clicks are supported.")
    screenshot_size, screen_size = _current_geometry()
    screen_x, screen_y = map_screenshot_point(x, y, screenshot_size, screen_size)
    _gui().click(screen_x, screen_y, button=button, clicks=clicks)
    return {
        "status": "clicked",
        "screenshot_x": int(x),
        "screenshot_y": int(y),
        "screen_x": screen_x,
        "screen_y": screen_y,
        "button": button,
        "clicks": clicks,
    }


def type_text(text: str) -> dict[str, str]:
    """Type literal ASCII text into the currently focused control."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Text must be a non-empty string.")
    if len(text) > MAX_TEXT_LENGTH:
        raise ValueError(f"Text is limited to {MAX_TEXT_LENGTH} characters per action.")
    if not text.isascii():
        raise ValueError("This keyboard typing method currently supports ASCII text only.")
    _gui().write(text, interval=0.008)
    return {"status": "typed", "characters": str(len(text))}


def press_key(key: str) -> dict[str, str]:
    """Press a restricted set of navigation and common editing shortcuts."""
    normalized = key.strip().lower().replace(" ", "")
    if normalized in _BLOCKED_KEYS or normalized not in _ALLOWED_KEYS:
        raise ValueError("That key or shortcut is not permitted.")
    keys = normalized.split("+")
    gui = _gui()
    gui.hotkey(*keys) if len(keys) > 1 else gui.press(normalized)
    return {"status": "pressed", "key": normalized}


def scroll(amount: int, x: int | None = None, y: int | None = None) -> dict[str, str]:
    """Scroll a bounded amount, optionally at screenshot pixel coordinates."""
    if not -8 <= int(amount) <= 8 or int(amount) == 0:
        raise ValueError("Scroll amount must be between -8 and 8, excluding zero.")
    gui = _gui()
    if (x is None) != (y is None):
        raise ValueError("Supply both x and y coordinates, or neither.")
    if x is not None and y is not None:
        screenshot_size, screen_size = _current_geometry()
        screen_x, screen_y = map_screenshot_point(x, y, screenshot_size, screen_size)
        gui.moveTo(screen_x, screen_y, duration=0.1)
    gui.scroll(int(amount))
    return {"status": "scrolled", "amount": str(amount)}
