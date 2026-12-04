"""Optional semantic Windows UI Automation helpers (Windows only)."""
from __future__ import annotations
import re

_BLOCKED = re.compile(r"\b(delete|remove|purchase|pay|submit|send|transfer|shutdown|restart)\b", re.I)

def _desktop():
    try:
        from pywinauto import Desktop
    except Exception as exc:
        raise RuntimeError("Install pywinauto on Windows: pip install pywinauto") from exc
    return Desktop(backend="uia")

def inspect_controls(window_title: str) -> dict:
    if not window_title.strip() or len(window_title) > 160:
        raise ValueError("Provide a window title.")
    matches = [w for w in _desktop().windows() if window_title.lower() in (w.window_text() or "").lower() and w.is_visible()]
    if len(matches) != 1:
        raise ValueError(f"Expected one matching visible window; found {len(matches)}.")
    window = matches[0]
    controls = []
    for item in window.descendants()[:250]:
        try:
            name = item.window_text()[:160]
            if name:
                controls.append({"name": name, "type": item.element_info.control_type,
                                 "enabled": bool(item.is_enabled()), "visible": bool(item.is_visible())})
        except Exception:
            continue
    return {"window": window.window_text(), "controls": controls}

def click_control(window_title: str, control_name: str) -> dict:
    if not control_name.strip() or len(control_name) > 120 or _BLOCKED.search(control_name):
        raise PermissionError("This UI Automation action is blocked.")
    matches = [w for w in _desktop().windows() if window_title.lower() in (w.window_text() or "").lower() and w.is_visible()]
    if len(matches) != 1:
        raise ValueError(f"Expected one matching visible window; found {len(matches)}.")
    controls = [c for c in matches[0].descendants() if c.window_text() == control_name and c.is_visible() and c.is_enabled()]
    if len(controls) != 1:
        raise ValueError(f"Expected one enabled visible control; found {len(controls)}.")
    if controls[0].element_info.control_type not in {"Button", "TabItem", "MenuItem", "ListItem"}:
        raise PermissionError("Only buttons, tabs, menu items, and list items can be activated.")
    controls[0].click_input()
    return {"status": "activated", "control": control_name}
