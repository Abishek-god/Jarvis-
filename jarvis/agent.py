"""Vision-guided, bounded tool-calling loop for JARVIS."""
from __future__ import annotations

import json
from jarvis import computer

COMPUTER_SYSTEM_RULES = """
You are controlling the user's Windows desktop through the available computer tools.
Work in short observe -> act -> verify cycles. Take a screenshot before coordinate actions,
use the latest screenshot, and verify important results with another screenshot.
Never invent coordinates or claim success without checking tool output and the screen.
Do not attempt to bypass logins, CAPTCHAs, security prompts, paywalls, or access controls.
Never expose, copy, or transmit passwords, API keys, recovery codes, or private data.
Do not use the computer to make purchases, transfer money, submit legal/official forms,
delete files/data, change security settings, or send/post messages without first asking
the user for explicit confirmation in chat. If confirmation is needed, stop and ask.
Do not run terminal commands, scripts, installers, or arbitrary code. There is no shell tool.
Only interact with visible, user-authorized applications and content.
If a task cannot be completed safely with these tools, explain the limitation.
"""

TOOLS = [
    {"type":"function","function":{"name":"desktop_screenshot","description":"Capture the current Windows desktop. Use before coordinate-based interaction.","parameters":{"type":"object","properties":{},"additionalProperties":False}}},
    {"type":"function","function":{"name":"list_windows","description":"List visible desktop window titles.","parameters":{"type":"object","properties":{},"additionalProperties":False}}},
    {"type":"function","function":{"name":"focus_window","description":"Focus one uniquely matching visible window by title.","parameters":{"type":"object","properties":{"title":{"type":"string"}},"required":["title"],"additionalProperties":False}}},
    {"type":"function","function":{"name":"click","description":"Click a visible UI element using screenshot pixel coordinates.","parameters":{"type":"object","properties":{"x":{"type":"integer"},"y":{"type":"integer"},"button":{"type":"string","enum":["left","right","middle"]},"clicks":{"type":"integer","enum":[1,2]}},"required":["x","y"],"additionalProperties":False}}},
    {"type":"function","function":{"name":"type_text","description":"Type literal text into the currently focused field. Do not use for secrets.","parameters":{"type":"object","properties":{"text":{"type":"string"}},"required":["text"],"additionalProperties":False}}},
    {"type":"function","function":{"name":"press_key","description":"Press an approved navigation/editing key or shortcut.","parameters":{"type":"object","properties":{"key":{"type":"string"}},"required":["key"],"additionalProperties":False}}},
    {"type":"function","function":{"name":"scroll","description":"Scroll the visible page or panel by a small bounded amount.","parameters":{"type":"object","properties":{"amount":{"type":"integer","minimum":-8,"maximum":8},"x":{"type":"integer"},"y":{"type":"integer"}},"required":["amount"],"additionalProperties":False}}},
    {"type":"function","function":{"name":"open_application","description":"Launch one of the approved apps: Notepad, Calculator, Paint, or VS Code.","parameters":{"type":"object","properties":{"name":{"type":"string","enum":["notepad","calculator","paint","vscode"]}},"required":["name"],"additionalProperties":False}}},
    {"type":"function","function":{"name":"open_website","description":"Open a complete HTTP or HTTPS URL in the default browser.","parameters":{"type":"object","properties":{"url":{"type":"string"}},"required":["url"],"additionalProperties":False}}},
]

def _execute(name: str, args: dict):
    if name == "desktop_screenshot":
        return computer.screenshot()
    if name == "list_windows":
        return computer.list_windows()
    if name == "focus_window":
        return computer.focus_window(**args)
    if name == "click":
        return computer.click(**args)
    if name == "type_text":
        return computer.type_text(**args)
    if name == "press_key":
        return computer.press_key(**args)
    if name == "scroll":
        return computer.scroll(**args)
    if name == "open_application":
        from jarvis.tools import open_application
        return {"status": open_application(**args)}
    if name == "open_website":
        from jarvis.tools import open_website
        return {"status": open_website(**args)}
    raise ValueError("Unknown computer tool.")

def run_computer_agent(client, model: str, messages: list[dict[str, str]], max_steps: int = 8) -> str:
    """Run at most max_steps tool rounds; screenshot results are passed as vision input."""
    conversation = list(messages)
    if not any(m.get("role") == "system" and "controlling the user's Windows desktop" in m.get("content", "") for m in conversation):
        conversation.insert(1 if conversation and conversation[0].get("role") == "system" else 0,
                            {"role":"system","content":COMPUTER_SYSTEM_RULES})
    for _ in range(max_steps):
        response = client.chat.completions.create(
            model=model, messages=conversation, tools=TOOLS, tool_choice="auto",
            temperature=0.2,
        )
        message = response.choices[0].message
        if not message.tool_calls:
            return (message.content or "I couldn't complete that desktop task.").strip()
        conversation.append(message.model_dump(exclude_none=True))
        for call in message.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
                result = _execute(call.function.name, args)
                image_url = result.pop("image_url", None) if isinstance(result, dict) else None
                conversation.append({"role":"tool","tool_call_id":call.id,"content":json.dumps(result,ensure_ascii=False)})
                if image_url:
                    conversation.append({"role":"user","content":[
                        {"type":"text","text":"Here is the latest desktop screenshot. Inspect it before deciding the next action."},
                        {"type":"image_url","image_url":{"url":image_url}},
                    ]})
            except Exception as exc:
                conversation.append({"role":"tool","tool_call_id":call.id,"content":json.dumps({"error":str(exc)})})
    return "I reached the computer-action limit for this turn. Tell me whether you'd like me to continue."
