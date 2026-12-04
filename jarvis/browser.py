"""Playwright browser context with bounded multi-tab management."""
from __future__ import annotations
import re
from typing import Any

_browser = None
_context = None
_runtime = None
_pages: list[Any] = []
_active = 0
_BLOCKED_LABEL = re.compile(r"\b(pay|purchase|buy now|checkout|submit|send|delete|remove|transfer|confirm order|place order)\b", re.I)

def _ensure_context():
    global _browser, _context, _runtime, _pages, _active
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        raise RuntimeError("Install the optional browser dependency with: pip install playwright") from exc
    if _context is None:
        _runtime = sync_playwright().start()
        _browser = _runtime.chromium.launch(headless=False)
        _context = _browser.new_context()
        _pages = [_context.new_page()]
        _active = 0
    return _context

def _page():
    _ensure_context()
    if not _pages:
        _pages.append(_context.new_page())
    return _pages[_active]

def _valid_url(url: str) -> str:
    from urllib.parse import urlparse
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only complete HTTP(S) URLs are allowed.")
    return url.strip()

def navigate(url: str) -> dict[str, Any]:
    target = _valid_url(url)
    page = _page()
    page.goto(target, wait_until="domcontentloaded", timeout=30000)
    return {"status": "navigated", "url": page.url, "title": page.title()[:300],
            "verified": page.url == target}

def inspect_page() -> dict[str, Any]:
    page = _page()
    return {"url": page.url, "title": page.title()[:300],
            "text": page.locator("body").inner_text(timeout=10000)[:12000],
            "links": page.locator("a").evaluate_all("(els) => els.slice(0,80).map(a => ({text:(a.innerText||a.getAttribute('aria-label')||'').trim().slice(0,160), href:a.href}))")}

def list_tabs() -> dict[str, Any]:
    _ensure_context()
    tabs = []
    for index, page in enumerate(list(_pages)):
        try:
            tabs.append({"index": index, "active": index == _active, "url": page.url, "title": page.title()[:200]})
        except Exception:
            tabs.append({"index": index, "active": index == _active, "closed": True})
    return {"tabs": tabs, "active_index": _active}

def new_tab(url: str = "about:blank") -> dict[str, Any]:
    global _active
    _ensure_context()
    if len(_pages) >= 8:
        raise ValueError("JARVIS browser is limited to 8 tabs.")
    page = _context.new_page()
    _pages.append(page)
    _active = len(_pages) - 1
    if url != "about:blank":
        target = _valid_url(url)
        page.goto(target, wait_until="domcontentloaded", timeout=30000)
    return {"status": "created", "index": _active, "url": page.url, "title": page.title()[:200]}

def select_tab(index: int) -> dict[str, Any]:
    global _active
    _ensure_context()
    if not isinstance(index, int) or not 0 <= index < len(_pages):
        raise ValueError("Unknown browser tab index.")
    if _pages[index].is_closed():
        raise ValueError("That browser tab is already closed.")
    _active = index
    return {"status": "selected", "index": index, "url": _page().url, "title": _page().title()[:200]}

def close_tab(index: int | None = None) -> dict[str, Any]:
    global _active, _pages
    _ensure_context()
    target = _active if index is None else index
    if not isinstance(target, int) or not 0 <= target < len(_pages):
        raise ValueError("Unknown browser tab index.")
    _pages[target].close()
    _pages.pop(target)
    if not _pages:
        _pages = [_context.new_page()]
        _active = 0
    else:
        previous_active = _active
        if target < previous_active:
            _active = previous_active - 1
        elif target == previous_active:
            _active = min(target, len(_pages) - 1)
        else:
            _active = previous_active
    return {"status": "closed", "active_index": _active, "tab_count": len(_pages)}

def click_text(label: str) -> dict[str, str]:
    if not label.strip() or len(label) > 120 or _BLOCKED_LABEL.search(label):
        raise PermissionError("This browser action is blocked or the label is invalid.")
    page = _page()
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
    page = _page()
    field = page.get_by_label(label, exact=True)
    if field.count() != 1:
        raise ValueError("Expected exactly one field with that accessible label.")
    field.fill(value, timeout=5000)
    return {"status": "filled", "label": label}

def close_browser() -> dict[str, str]:
    global _browser, _context, _runtime, _pages, _active
    if _browser is not None:
        _browser.close()
    if _runtime is not None:
        _runtime.stop()
    _browser = _context = _runtime = None
    _pages = []
    _active = 0
    return {"status": "closed"}
