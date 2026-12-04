"""Optional Playwright browser session with conservative interaction guards."""
from __future__ import annotations
import re
from typing import Any

_browser = None
_page = None
_BLOCKED_LABEL = re.compile(r"\b(pay|purchase|buy now|checkout|submit|send|delete|remove|transfer|confirm order|place order)\b", re.I)

def _get_page():
    global _browser, _page
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        raise RuntimeError("Install the optional browser dependency with: pip install playwright") from exc
    if _page is None:
        # Keep Playwright driver alive for the session.
        if not hasattr(_get_page, "_runtime"):
            _get_page._runtime = sync_playwright().start()
        runtime = _get_page._runtime
        _browser = runtime.chromium.launch(headless=False)
        _page = _browser.new_page()
    return _page

def navigate(url: str) -> dict[str, Any]:
    from urllib.parse import urlparse
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only complete HTTP(S) URLs are allowed.")
    page = _get_page()
    page.goto(url.strip(), wait_until="domcontentloaded", timeout=30000)
    return {"url": page.url, "title": page.title()[:300]}

def inspect_page() -> dict[str, Any]:
    page = _get_page()
    return {"url": page.url, "title": page.title()[:300],
            "text": page.locator("body").inner_text(timeout=10000)[:12000],
            "links": page.locator("a").evaluate_all("(els) => els.slice(0,80).map(a => ({text:(a.innerText||a.getAttribute('aria-label')||'').trim().slice(0,160), href:a.href}))")}

def click_text(label: str) -> dict[str, str]:
    if not label.strip() or len(label) > 120 or _BLOCKED_LABEL.search(label):
        raise PermissionError("This browser action is blocked or the label is invalid.")
    page = _get_page()
    locator = page.get_by_text(label, exact=True)
    if locator.count() != 1:
        raise ValueError("Expected exactly one visible matching text element.")
    locator.click(timeout=5000)
    return {"status": "clicked", "label": label, "url": page.url}

def fill_field(label: str, value: str) -> dict[str, str]:
    if not label.strip() or len(label) > 120 or len(value) > 2000:
        raise ValueError("Invalid field label or value length.")
    if re.search(r"password|passcode|otp|verification|credit.?card|cvv|secret|api.?key", label, re.I):
        raise PermissionError("JARVIS will not enter credentials or payment details.")
    page = _get_page()
    field = page.get_by_label(label, exact=True)
    if field.count() != 1:
        raise ValueError("Expected exactly one field with that accessible label.")
    field.fill(value, timeout=5000)
    return {"status": "filled", "label": label}

def close_browser() -> dict[str, str]:
    global _browser, _page
    if _browser is not None:
        _browser.close()
    _browser = None
    _page = None
    runtime = getattr(_get_page, "_runtime", None)
    if runtime is not None:
        runtime.stop()
        delattr(_get_page, "_runtime")
    return {"status": "closed"}
