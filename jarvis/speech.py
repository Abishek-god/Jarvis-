"""Deepgram cloud STT/TTS with continuous utterance capture and local barge-in."""
from __future__ import annotations
import io
import queue
import threading
import time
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
        self.api_key, self.timeout = api_key, timeout
        self.headers = {"Authorization": f"Token {api_key}"}

    def record_utterance(
        self, sample_rate: int = 16000, silence_seconds: float = 1.0,
        idle_timeout: float = 9.0, max_seconds: float = 22.0,
        energy_threshold: float = 420.0, stop_event: threading.Event | None = None,
    ) -> str | None:
        """Record one speech turn until silence. None means the conversation went idle."""
        frame_samples = 320  # 20 ms at 16 kHz
        silence_frames = max(1, int(silence_seconds / 0.02))
        max_frames = int(max_seconds / 0.02)
        idle_frames = int(idle_timeout / 0.02)
        captured: list[bytes] = []
        started = False
        quiet = 0
        idle = 0
        with sd.InputStream(samplerate=sample_rate, channels=1, dtype="int16",
                            blocksize=frame_samples) as stream:
            for _ in range(max_frames):
                if stop_event is not None and stop_event.is_set():
                    return None
                data, overflowed = stream.read(frame_samples)
                frame = np.asarray(data, dtype=np.int16).reshape(-1)
                rms = float(np.sqrt(np.mean(frame.astype(np.float32) ** 2)))
                voiced = rms >= energy_threshold
                if not started:
                    if voiced:
                        started = True
                        captured.append(frame.tobytes())
                    else:
                        idle += 1
                        if idle >= idle_frames:
                            return None
                    continue
                captured.append(frame.tobytes())
                quiet = 0 if voiced else quiet + 1
                if quiet >= silence_frames:
                    break
        if not captured:
            return ""
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(b"".join(captured))
        response = requests.post(
            "https://api.deepgram.com/v1/listen",
            params={"model": "nova-3", "language": "en-US", "smart_format": "true"},
            headers={**self.headers, "Content-Type": "audio/wav"},
            data=wav_buffer.getvalue(),
            timeout=self.timeout,
        )
        response.raise_for_status()
        return (response.json().get("results", {}).get("channels", [{}])[0]
                .get("alternatives", [{}])[0].get("transcript", "").strip())

    def record_and_transcribe(self, duration_seconds: int = 6, sample_rate: int = 16000, language: str = "en-US") -> str:
        """Compatibility method for fixed-duration capture."""
        frames = int(duration_seconds * sample_rate)
        audio = sd.rec(frames, samplerate=sample_rate, channels=1, dtype="int16")
        sd.wait()
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wav_file:
            wav_file.setnchannels(1); wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate); wav_file.writeframes(audio.tobytes())
        response = requests.post(
            "https://api.deepgram.com/v1/listen",
            params={"model":"nova-3","language":language,"smart_format":"true"},
            headers={**self.headers,"Content-Type":"audio/wav"},
            data=wav_buffer.getvalue(),timeout=self.timeout)
        response.raise_for_status()
        return (response.json().get("results",{}).get("channels",[{}])[0]
                .get("alternatives",[{}])[0].get("transcript","").strip())

    def speak(self, text: str, voice: str = "aura-2-thalia-en",
              interrupt_event: threading.Event | None = None) -> bool:
        """Speak response; say 'Hey Jarvis' during playback to interrupt it locally.

        Returns True if interrupted. Wake-word inference is local; no microphone
        audio is transmitted by the interruption monitor.
        """
        if not text.strip():
            return False
        response = requests.post(
            "https://api.deepgram.com/v1/speak",
            params={"model":voice,"encoding":"linear16","sample_rate":24000},
            headers={**self.headers,"Content-Type":"application/json"},
            json={"text":text},timeout=self.timeout)
        response.raise_for_status()
        pcm = np.frombuffer(response.content,dtype=np.int16)
        if not pcm.size:
            return False
        if interrupt_event is None:
            sd.play(pcm,samplerate=24000); sd.wait()
            return False

        stop_monitor = threading.Event()
        frames: queue.Queue[np.ndarray] = queue.Queue(maxsize=10)
        detected = threading.Event()
        def on_audio(indata, _frame_count, _time_info, _status):
            try: frames.put_nowait(indata[:,0].copy())
            except queue.Full: pass
        def monitor():
            try:
                from openwakeword.model import Model
                model = Model(wakeword_models=["hey_jarvis"])
                with sd.InputStream(samplerate=16000,channels=1,dtype="int16",
                                    blocksize=1280,callback=on_audio):
                    while not stop_monitor.is_set():
                        try: audio=frames.get(timeout=0.15)
                        except queue.Empty: continue
                        scores=model.predict(audio)
                        if scores and max(float(v) for v in scores.values()) >= 0.5:
                            detected.set(); interrupt_event.set()
                            sd.stop()
                            return
            except Exception:
                # Keep TTS usable if the optional barge-in monitor cannot open the mic.
                return
        thread=threading.Thread(target=monitor,name="jarvis-barge-in",daemon=True)
        thread.start()
        try:
            sd.play(pcm,samplerate=24000)
            while True:
                stream=sd.get_stream()
                if interrupt_event.is_set() or stream is None or not stream.active:
                    break
                time.sleep(0.05)
            if interrupt_event.is_set():
                sd.stop()
            else:
                sd.wait()
        finally:
            stop_monitor.set()
            sd.stop()
            thread.join(timeout=1.5)
        return detected.is_set()
