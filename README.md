# JARVIS AI

A Windows-native desktop assistant with local "Hey Jarvis" wake-word detection, automatic Windows startup, background tray operation, continuous voice turns, local barge-in interruption, and SQLite conversation history.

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
- Automation: explicit allowlisted tools with user approval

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

## Privacy and safety

- Wake-word and barge-in detection are local; those microphone streams are not sent to cloud services.
- After activation, each detected speech turn is sent to Deepgram for transcription; the transcript is sent to the configured LLM.
- Local SQLite stores conversation text on this PC. Clear it from the tray menu at any time.
- The tray menu can pause/resume wake-word listening, disable Windows startup, or exit JARVIS.
- JARVIS must not execute arbitrary model-generated shell commands. Desktop actions remain narrow, allowlisted tools. Destructive or externally visible actions require explicit confirmation.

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
- [ ] Runtime validation on Windows with real microphone, speakers, wake model, and provider credentials
- [ ] More robust acoustic echo cancellation and configurable microphone sensitivity

## Validation status

The implementation has been committed to the feature branch. It has not been executed on the user's Windows PC. Real microphone and speaker behavior, openWakeWord model availability, simultaneous input/output support, and API credentials require device testing. Barge-in relies on hearing the local wake phrase while TTS is playing; speaker echo and microphone hardware can affect detection.
