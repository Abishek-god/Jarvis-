# JARVIS AI

A Windows-native desktop assistant with local "Hey Jarvis" wake-word detection, automatic Windows startup, background tray operation, and cloud speech/LLM responses after activation.

## Always-on behavior

1. On first launch, JARVIS registers itself in the current Windows user's Startup registry key. No administrator rights are required.
2. At later Windows sign-ins, it starts in the background and appears in the system tray.
3. openWakeWord processes microphone frames locally to detect "Hey Jarvis". Ambient audio is not uploaded for wake-word detection.
4. After activation, JARVIS records a six-second command, sends that clip to Deepgram for transcription, sends the transcript to the configured cloud LLM, and speaks the answer with Deepgram Aura-2.
5. Closing the window hides JARVIS in the tray. Use the tray menu's Exit JARVIS item to stop it completely.

The first openWakeWord initialization may download and cache its model files. Internet access is needed for this one-time setup. Wake-word inference itself runs locally.

## Architecture

- Desktop UI: PySide6 native Windows application
- Wake word: openWakeWord Hey Jarvis model, local inference
- Audio capture/playback: sounddevice
- Speech-to-text / text-to-speech: Deepgram cloud APIs
- LLM: OpenAI-compatible cloud API (OmniRoute supported)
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

The first launch enables Start with Windows by default. Change this from the JARVIS system-tray menu. The wake-word model may take longer to initialize on the first run while its files are downloaded.

## Configuration

- LLM_BASE_URL: OpenAI-compatible API base URL, including /v1
- LLM_API_KEY: API key for the LLM provider
- LLM_MODEL: model identifier supported by the provider
- DEEPGRAM_API_KEY: Deepgram API key for transcription and speech synthesis

Keep credentials in your local .env file or Windows Credential Manager. Never commit .env.

## Privacy and safety

- Wake-word audio is analyzed on the local PC; the wake-word worker makes no network requests.
- A command is sent to Deepgram only after the wake phrase activates JARVIS. Current command capture is six seconds.
- The tray menu can pause/resume wake-word listening, disable Windows startup, or exit JARVIS.
- JARVIS must not execute arbitrary model-generated shell commands. Desktop actions remain narrow, allowlisted tools. Destructive or externally visible actions require explicit confirmation.

## Development status

- [x] Futuristic PySide6 desktop chat shell
- [x] OpenAI-compatible cloud LLM adapter
- [x] Deepgram STT and Aura-2 TTS adapters
- [x] Local openWakeWord Hey Jarvis listener
- [x] Voice command → cloud STT → cloud LLM → cloud TTS flow
- [x] Windows per-user startup registration and tray background mode
- [x] Tray controls for startup, pause/resume listening, and exit
- [ ] Continuous/streaming command capture (current command window is six seconds)
- [ ] Persistent conversation memory and installer
- [ ] Runtime validation on Windows with real microphone and provider credentials

Validation note: the implementation is committed to a feature branch, but it has not been run on the user's Windows PC. Microphone compatibility, model download, Windows startup behavior, and API credentials still require real-device testing.
