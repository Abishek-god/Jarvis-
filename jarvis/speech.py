"""Deepgram cloud STT/TTS adapters for the first voice milestone.

STT uses a short push-to-talk recording submitted as WAV. This deliberately
keeps microphone capture explicit; continuous/background listening is not
started automatically.
"""
from __future__ import annotations

import io
import wave

import numpy as np
import requests
import sounddevice as sd


class SpeechConfigurationError(RuntimeError):
    pass


class DeepgramSpeech:
    def __init__(self, api_key: str, timeout: int = 45) -> None:
        if not api_key:
            raise SpeechConfigurationError("Set DEEPGRAM_API_KEY in your .env file.")
        self.api_key = api_key
        self.timeout = timeout
        self.headers = {"Authorization": f"Token {api_key}"}

    def record_and_transcribe(
        self, duration_seconds: int = 6, sample_rate: int = 16000, language: str = "en-US"
    ) -> str:
        """Record a fixed, visible push-to-talk clip and return its transcript."""
        frames = int(duration_seconds * sample_rate)
        audio = sd.rec(frames, samplerate=sample_rate, channels=1, dtype="int16")
        sd.wait()

        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(audio.tobytes())

        response = requests.post(
            "https://api.deepgram.com/v1/listen",
            params={"model": "nova-3", "language": language, "smart_format": "true"},
            headers={**self.headers, "Content-Type": "audio/wav"},
            data=wav_buffer.getvalue(),
            timeout=self.timeout,
        )
        response.raise_for_status()
        payload = response.json()
        return (
            payload.get("results", {})
            .get("channels", [{}])[0]
            .get("alternatives", [{}])[0]
            .get("transcript", "")
            .strip()
        )

    def speak(self, text: str, voice: str = "aura-2-thalia-en") -> None:
        """Synthesize a response and play 24 kHz, 16-bit mono PCM audio."""
        if not text.strip():
            return
        response = requests.post(
            "https://api.deepgram.com/v1/speak",
            params={"model": voice, "encoding": "linear16", "sample_rate": 24000},
            headers={**self.headers, "Content-Type": "application/json"},
            json={"text": text},
            timeout=self.timeout,
        )
        response.raise_for_status()
        pcm = np.frombuffer(response.content, dtype=np.int16)
        if pcm.size:
            sd.play(pcm, samplerate=24000)
            sd.wait()
