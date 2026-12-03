# JARVIS AI

A Windows-first, voice-enabled desktop assistant built with Python, PySide6, cloud LLM inference through an OpenAI-compatible endpoint, and Deepgram speech services.

## Current milestone

This repository starts with the desktop application foundation and provider configuration. The first implementation milestone is a reliable text-chat shell; speech capture, transcription, speech synthesis, tool execution, and persistent memory are added as separate modules.

## Architecture

- **Desktop UI:** PySide6 (native Windows application)
- **LLM:** OpenAI-compatible cloud API (OmniRoute supported)
- **STT/TTS:** Deepgram cloud APIs
- **Audio:** sounddevice
- **Memory:** SQLite (planned)
- **Automation:** explicit allowlisted tools with user approval

## Requirements

- Windows 10/11
- Python 3.11+
- Cloud API credentials for the selected providers

## Setup (PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` with your provider credentials, then run:

```powershell
python main.py
```

## Configuration

- `LLM_BASE_URL`: OpenAI-compatible API base URL, including `/v1`
- `LLM_API_KEY`: API key for the LLM provider
- `LLM_MODEL`: model identifier supported by the provider
- `DEEPGRAM_API_KEY`: Deepgram API key (used by speech modules as they are enabled)

Keep credentials in your local `.env` file or Windows Credential Manager. Never commit `.env`.

## Safety model

JARVIS must not execute arbitrary model-generated shell commands. Desktop actions are implemented as narrow, allowlisted tools. Destructive or externally visible actions require explicit confirmation. Microphone activity must always be visible and user-controlled.

## Development status

- [x] Repository and project foundation
- [x] Futuristic PySide6 desktop chat shell
- [x] OpenAI-compatible cloud LLM adapter
- [x] Deepgram short-clip STT and Aura-2 TTS service adapters
- [x] Initial allowlisted Windows application and website tools
- [ ] Wire push-to-talk and spoken replies into the desktop UI
- [ ] Move all speech/network work into cancellable background workers
- [ ] Add structured LLM tool calling and approval prompts
- [ ] SQLite conversation history and installer

The current UI supports text chat. Speech adapters and safe desktop tools are present as separate modules but are not yet connected to UI controls. Runtime validation on Windows with real API credentials is still required.
