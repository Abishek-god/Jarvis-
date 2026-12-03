"""Local-only Hey Jarvis wake-word detection."""
from __future__ import annotations
import queue
import threading
import numpy as np
import sounddevice as sd
from PySide6.QtCore import QObject, Signal, Slot

class WakeWordWorker(QObject):
    detected = Signal()
    failed = Signal(str)
    finished = Signal()
    def __init__(self, stop_event: threading.Event, threshold: float = 0.5) -> None:
        super().__init__()
        self.stop_event, self.threshold = stop_event, threshold
    @Slot()
    def run(self) -> None:
        try:
            from openwakeword.model import Model
            # Model assets are downloaded/cached on first use; inference is local.
            model = Model(wakeword_models=["hey_jarvis"])
            frames: queue.Queue[np.ndarray] = queue.Queue(maxsize=12)
            def on_audio(indata, _frames, _time_info, _status) -> None:
                try: frames.put_nowait(indata[:, 0].copy())
                except queue.Full: pass
            with sd.InputStream(samplerate=16000, channels=1, dtype="int16",
                                blocksize=1280, callback=on_audio):
                while not self.stop_event.is_set():
                    try: audio = frames.get(timeout=0.25)
                    except queue.Empty: continue
                    scores = model.predict(audio)
                    if scores and max(float(x) for x in scores.values()) >= self.threshold:
                        self.detected.emit()
                        break
        except Exception as exc:
            self.failed.emit(f"Local wake-word listener failed: {exc}")
        finally:
            self.finished.emit()
