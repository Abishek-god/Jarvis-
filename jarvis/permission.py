"""Central fail-closed authorization policy for computer-use actions.

Read-only inspection is allowed by default. State-changing tools require an
explicit approval callback supplied by the desktop host. Sensitive actions
remain blocked even if a callback accidentally approves them.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

ApprovalCallback = Callable[[str], bool]

_BLOCKED = re.compile(
    r"\b(password|passcode|one[- ]time code|otp|verification code|"
    r"credit.?card|cvv|bank account|api.?key|access token|secret|"
    r"delete|remove|purchase|buy now|checkout|pay|transfer|submit|"
    r"send message|post message|publish|shutdown|restart|security settings)\b",
    re.IGNORECASE,
)

_CONFIRMATION_REQUIRED = {
    "click": "Click a desktop coordinate",
    "type_text": "Type text into the focused desktop application",
    "press_key": "Press a desktop keyboard shortcut",
    "scroll": "Scroll the desktop",
    "focus_window": "Change the focused desktop window",
    "uia_click": "Activate a Windows UI control",
    "browser_click_text": "Click a webpage element",
    "browser_fill_field": "Fill a webpage form field",
    "workspace_write": "Create or overwrite a workspace file",
    "workspace_mkdir": "Create a workspace directory",
    "open_application": "Launch a desktop application",
    "open_website": "Open a website in the default browser",
    "browser_navigate": "Navigate the JARVIS browser",
    "browser_close": "Close the JARVIS browser session",
    "browser_new_tab": "Open a new JARVIS browser tab",
    "browser_select_tab": "Switch the active JARVIS browser tab",
    "browser_close_tab": "Close a JARVIS browser tab",
    "run_diagnostic_task": "Run a local diagnostic or project command",
}

def authorize_tool(
    name: str,
    arguments: dict[str, Any],
    approval_callback: ApprovalCallback | None = None,
) -> None:
    """Authorize a tool or raise; no approval callback means deny mutations."""
    if not isinstance(arguments, dict):
        raise PermissionError("Tool arguments must be an object.")

    # Never allow known sensitive intents through a generic confirmation dialog.
    for key in ("label", "control_name", "text", "value", "content", "url", "name", "task"):
        value = arguments.get(key)
        if isinstance(value, str) and _BLOCKED.search(value):
            raise PermissionError(
                "Blocked by JARVIS safety policy: sensitive or consequential action detected."
            )

    description = _CONFIRMATION_REQUIRED.get(name)
    if description is None:
        return

    if approval_callback is None:
        raise PermissionError(
            f"Approval required: {description}. The desktop host has not provided "
            "an approval dialog, so JARVIS failed closed."
        )

    # Show the user the target/action details without exposing URL query strings.
    visible = {}
    for key in ("x", "y", "button", "clicks", "title", "name", "url",
                "window_title", "control_name", "label", "key", "amount",
                "relative_path", "task", "text", "value", "index"):
        value = arguments.get(key)
        if isinstance(value, str):
            if key == "url":
                from urllib.parse import urlsplit, urlunsplit
                parts = urlsplit(value)
                value = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
            if len(value) > 180:
                value = value[:180] + "…"
            visible[key] = value
        elif isinstance(value, (int, float, bool)):
            visible[key] = value
    if isinstance(arguments.get("content"), str):
        content = arguments["content"]
        visible["content_preview"] = content[:180] + ("…" if len(content) > 180 else "")
        visible["content_length"] = len(content)
    approval_details = (
        f"{description}\nTool: {name}\n"
        f"Requested details: {visible if visible else 'No additional parameters'}\n\n"
        "Approve only if you recognize and intend this exact action."
    )

    try:
        approved = approval_callback(approval_details)
    except Exception as exc:
        raise PermissionError("Approval could not be verified; action denied.") from exc

    if approved is not True:
        raise PermissionError("Action was not approved; nothing was executed.")
