# JARVIS AI

A Windows-native desktop assistant with local "Hey Jarvis" wake-word detection, automatic Windows startup, background tray operation, continuous voice turns, local barge-in interruption, SQLite conversation history, and a vision-guided computer-use agent.

## Always-on and voice behavior

1. On first launch, JARVIS registers itself in the current Windows user's Startup registry key. No administrator rights are required.
2. At later Windows sign-ins, it starts in the background and appears in the system tray.
3. openWakeWord processes microphone frames locally to detect "Hey Jarvis". Ambient wake-word audio is not uploaded.
4. After activation, JARVIS listens for a complete utterance, ending after a period of silence. There is no fixed six-second command limit.
5. The utterance is sent to Deepgram for transcription, then to the configured cloud LLM. Deepgram Aura-2 speaks the response.
6. After speaking, JARVIS automatically listens for the next turn. The conversation session ends after approximately nine seconds without a new utterance; the wake-word listener then resumes.
7. While JARVIS is speaking, say "Hey Jarvis" to interrupt playback locally and begin another command.
8. Closing the window hides JARVIS in the tray. Use Exit JARVIS to stop it completely.

Wake-word model files may be downloaded and cached on first use. Wake-word inference and barge-in detection run locally. Speech recognition, LLM responses, and voice synthesis use configured cloud services after activation.

## Persistent conversation memory

Conversation turns are stored locally in SQLite at:

    %LOCALAPPDATA%\JARVIS AI\memory.sqlite3

Recent turns are restored on startup and supplied as conversation context to the LLM. Use the system-tray menu's **Clear local conversation memory** action to permanently delete the stored chat history. This is conversation history, not an autonomous profile or hidden personal-data collection.

## Architecture

- Desktop UI: PySide6 native Windows application
- Wake word and barge-in: openWakeWord local inference
- Audio capture/playback: sounddevice
- Speech-to-text / text-to-speech: Deepgram cloud APIs
- LLM: OpenAI-compatible cloud API (OmniRoute supported)
- Persistent history: SQLite on the local PC
- Startup: per-user Windows Run registry entry
- Computer use: screenshot-guided controls plus optional semantic Windows UI Automation
- Browser: Playwright-managed browser navigation, page inspection, ordinary text clicks, and labelled non-secret field filling (no form submission)
- Files: workspace-scoped text/code read, create, edit, list, and directory creation; no delete operation
- Terminal: finite allowlist of diagnostics, Git status, compile, and project-test tasks; no free-form command execution
- Planning: persistent SQLite task plans; completion requires recorded verification evidence
- Activity audit: local privacy-filtered tool event log with a native system-tray viewer
- Browser: bounded multi-tab context (maximum 8 tabs), tab listing, selection, and closure

## Requirements

- Windows 10/11
- Python 3.11+
- Microphone and speakers
- Deepgram and cloud LLM credentials

## Setup (PowerShell)

    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    Copy-Item .env.example .env

Edit .env with your provider credentials, then run:

    python main.py

The first launch enables Start with Windows by default. Change this from the JARVIS system-tray menu. The wake-word model may take longer to initialize on first run while its files are downloaded.

## Configuration

- LLM_BASE_URL: OpenAI-compatible API base URL, including /v1
- LLM_API_KEY: API key for the LLM provider
- LLM_MODEL: model identifier supported by the provider
- DEEPGRAM_API_KEY: Deepgram API key for transcription and speech synthesis

Keep credentials in your local .env file or Windows Credential Manager. Never commit .env.

## Windows computer-use agent

JARVIS can inspect the desktop using screenshots and (on Windows) semantic UI Automation, list/focus windows, click visible controls, type ordinary text, use restricted shortcuts, scroll, and launch approved apps. Its Playwright browser can navigate HTTP(S) pages, inspect page text/links, click ordinary text, and fill labelled non-secret fields without submitting forms. Workspace file tools list/read/create/edit approved text/code files and create folders under the JARVIS workspace. A finite terminal allowlist supports Python version, Git status, project compilation, and unit tests; it does not accept shell command strings. Multi-step work can be tracked with a task plan and step-status ledger. The agent is bounded to ten tool rounds by default. The cloud model receives the user's request and desktop screenshots when needed; mouse/keyboard execution happens locally through PyAutoGUI. Screenshot coordinates are translated to the actual Windows display resolution, including when the image is resized. The configured model/provider must support OpenAI-compatible tool calling and image inputs for visual desktop operation. The current typing method supports ASCII text; Unicode/Tamil keyboard input needs a dedicated paste implementation.

The terminal interface is intentionally not a general shell: it exposes only fixed diagnostics/test tasks. File access is confined to the configured JARVIS workspace (default: Documents/JARVIS Workspace), limits files to approved text/code extensions and 1 MB, and exposes no delete operation. Browser automation does not submit forms or handle credentials/payment fields. UI Automation is optional and Windows-only; Playwright requires a browser installation (run `playwright install chromium` once). Keep the desktop visible and supervise JARVIS. Task plans and the privacy-filtered activity log persist locally in `%LOCALAPPDATA%\\JARVIS AI\\activity.sqlite3`. The audit log omits typed text, field values, file contents, and URL query strings. Browser tabs share one JARVIS-managed context and are limited to eight; they are not a persistent authenticated browser profile.

## Action authorization and approval integration

The computer-use agent now routes every tool call through `jarvis.permission.authorize_tool`.
Read-only inspection is allowed by default. State-changing actions (desktop clicks and typing,
browser interactions, workspace writes, app launches, navigation, and diagnostic execution)
require an explicit approval callback from the desktop host. If no callback is supplied, or if
the callback errors or returns anything other than literal `True`, the action is denied before
the subsystem is called. Known sensitive or consequential action labels are blocked even when
a callback approves the request.

The agent API accepts `approval_callback(description) -> bool`. The callback must display the
specific action to the user and return an explicit decision; it must not approve based only on
model intent. The current desktop window does not yet provide this callback, so mutating
computer-agent tools intentionally fail closed until a native approval dialog is integrated.
This is a security boundary, not a claim that a confirmation UI is already present.

## Privacy and safety

- Wake-word and barge-in detection are local; those microphone streams are not sent to cloud services.
- After activation, each detected speech turn is sent to Deepgram for transcription; the transcript is sent to the configured LLM.
- Local SQLite stores conversation text on this PC. Clear it from the tray menu at any time.
- The tray menu can pause/resume wake-word listening, disable Windows startup, or exit JARVIS.
- JARVIS does not execute arbitrary model-generated shell commands. Desktop interaction uses a small set of validated local UI tools. The agent is instructed to request confirmation before destructive or externally visible actions; supervise the desktop while it runs.

## Development status

- [x] Futuristic PySide6 desktop chat shell
- [x] OpenAI-compatible cloud LLM adapter
- [x] Deepgram STT and Aura-2 TTS adapters
- [x] Local openWakeWord listener and Windows startup/tray mode
- [x] Continuous utterance capture with silence-based end-of-turn detection
- [x] Continuous multi-turn voice conversation after one wake phrase
- [x] Local "Hey Jarvis" barge-in to interrupt TTS playback
- [x] SQLite conversation history restored on app startup
- [x] Tray action to clear local conversation history
- [x] Unit tests for SQLite memory
- [x] Screenshot-guided computer-use tool loop
- [x] Bounded mouse, keyboard, window, scroll, app-launch, and website tools
- [x] Workspace-scoped text/code file tools with path traversal protection and no delete API
- [x] Finite allowlisted terminal diagnostics, compile, Git status, and test tasks
- [x] Playwright browser navigation, page inspection, safe text click, and non-secret field fill
- [x] Optional Windows UI Automation control inspection and constrained activation
- [x] In-session task planning and step-status tracking
- [x] Tool-level guards for sensitive browser labels and credential fields
- [x] Unit tests for screenshot-to-display coordinate mapping and tool-call message ordering
- [ ] Runtime validation of Playwright browser installation and provider tool-calling/vision support
- [ ] Runtime validation of Windows UI Automation on a real Windows desktop
- [ ] Runtime validation on Windows with real microphone, speakers, wake model, and provider credentials
- [ ] More robust acoustic echo cancellation and configurable microphone sensitivity

## Validation status

The implementation has been committed to the feature branch. It has not been executed on the user's Windows PC. Real microphone and speaker behavior, openWakeWord model availability, simultaneous input/output support, and API credentials require device testing. Barge-in relies on hearing the local wake phrase while TTS is playing; speaker echo and microphone hardware can affect detection.


## Native action approval dialog

The desktop host now supplies the agent's approval callback. When a tool requests a
state-changing action, JARVIS displays a native Qt confirmation dialog on the GUI thread,
including the tool name and a bounded preview of its target parameters. The default choice
is **No**. Closing the dialog, a dialog error, or a 180-second timeout denies the action.
URL query strings and fragments are omitted from the approval preview. Voice and typed
requests use the same approval path.

This dialog is a user-consent checkpoint, not a guarantee that every website or desktop
application is safe. The policy still blocks recognized sensitive/consequential actions,
and users should review each prompt before approving it.


## Persistent workflows, browser tabs, and activity audit

Task plans are stored in the local SQLite database and survive application restarts. A step cannot be marked completed unless the agent supplies explicit verification evidence; tool execution alone is not proof of success. The browser supports up to eight tabs in one managed Playwright context, with list, open, select, and close operations. Tab changes require the native approval dialog.

The system tray's **View recent activity log** item displays recent computer-use events. The log records tool name, outcome, a restricted target summary, and timestamp. It deliberately excludes typed text, form values, file contents, and URL query strings. The log is local to this Windows user profile. Browser context is session-scoped and is not a persistent login/session store.
