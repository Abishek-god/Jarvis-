"""JARVIS UI with local wake-word detection and background tray operation."""
from __future__ import annotations
import threading
from PySide6.QtCore import QObject, QThread, Signal, Slot, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QMenu, QPushButton, QSystemTrayIcon, QTextBrowser,
    QVBoxLayout, QWidget, QStyle)
from jarvis.config import Settings
from jarvis.llm import LLMClient, LLMConfigurationError
from jarvis.speech import DeepgramSpeech
from jarvis.startup import WindowsStartup
from jarvis.wakeword import WakeWordWorker

class ReplyWorker(QObject):
    finished = Signal(str)
    failed = Signal(str)
    def __init__(self, client, messages):
        super().__init__(); self.client, self.messages = client, messages
    @Slot()
    def run(self):
        try: self.finished.emit(self.client.reply(self.messages))
        except Exception as exc: self.failed.emit(f"LLM request failed: {exc}")

class VoiceCommandWorker(QObject):
    finished = Signal(str, str)
    failed = Signal(str)
    def __init__(self, settings, client, messages):
        super().__init__(); self.settings, self.client, self.messages = settings, client, messages
    @Slot()
    def run(self):
        try:
            speech = DeepgramSpeech(self.settings.deepgram_api_key, self.settings.llm_timeout_seconds)
            transcript = speech.record_and_transcribe(duration_seconds=6)
            if not transcript:
                self.failed.emit("I didn't catch that. Say Hey Jarvis and try again."); return
            answer = self.client.reply(self.messages + [{"role":"user","content":transcript}])
            speech.speak(answer)
            self.finished.emit(transcript, answer)
        except Exception as exc: self.failed.emit(f"Voice request failed: {exc}")

class JarvisWindow(QMainWindow):
    def __init__(self, settings: Settings, startup: WindowsStartup | None = None):
        super().__init__()
        self.settings, self.startup = settings, startup or WindowsStartup(settings.app_name)
        self.client = None
        self.messages = [{"role":"system","content":"You are JARVIS AI, a concise Windows desktop assistant. Never claim an action happened unless a verified tool performed it."}]
        self._wake_stop = threading.Event()
        self._wake_thread = self._wake_worker = None
        self._voice_pending = False
        self._shutting_down = False
        self._active_thread = self._active_worker = None
        self.setWindowTitle(settings.app_name); self.resize(1120,760); self.setMinimumSize(760,560)
        self._build_ui(); self._build_tray()
        if settings.llm_configured:
            try: self.client = LLMClient(settings)
            except LLMConfigurationError as exc: self._set_status(str(exc))
        self._start_wake_listener()

    def _build_ui(self):
        self.setStyleSheet("""
        QMainWindow,QWidget{background:#071321;color:#DCEBFA}
        QLabel#brand{color:#67D9FF;font-size:25px;font-weight:700;letter-spacing:3px}
        QLabel#status{color:#70D6B2;font-size:12px}
        QTextBrowser{background:#0B1C2D;border:1px solid #183B56;border-radius:14px;padding:16px;color:#E2F2FF;font-size:14px}
        QLineEdit{background:#10263A;border:1px solid #24516E;border-radius:12px;padding:14px;color:white;font-size:14px}
        QPushButton{background:#087EAA;border:0;border-radius:12px;padding:13px 20px;color:white;font-weight:700}
        QPushButton:disabled{background:#34495A;color:#9BAAB5}""")
        root=QWidget(); layout=QVBoxLayout(root); layout.setContentsMargins(28,24,28,24); layout.setSpacing(16)
        header=QHBoxLayout(); brand=QLabel("J A R V I S   A I"); brand.setObjectName("brand")
        self.status=QLabel("INITIALIZING"); self.status.setObjectName("status")
        header.addWidget(brand); header.addStretch(); header.addWidget(self.status); layout.addLayout(header)
        self.orb=QLabel("◉"); self.orb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.orb.setStyleSheet("color:#38CFFF;font-size:66px;padding:4px"); layout.addWidget(self.orb)
        intro=QLabel("Say “Hey Jarvis” to activate your assistant."); intro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        intro.setStyleSheet("color:#91AFC4;font-size:14px"); layout.addWidget(intro)
        self.chat=QTextBrowser(); self.chat.setOpenExternalLinks(True)
        self.chat.append("<h3 style='color:#67D9FF'>JARVIS AI</h3><p>Wake-word detection runs locally. Ambient audio is not sent to the cloud. After activation, a short command recording is sent to Deepgram for transcription.</p>")
        layout.addWidget(self.chat,1)
        composer=QHBoxLayout(); self.input=QLineEdit(); self.input.setPlaceholderText("Message JARVIS AI...")
        self.input.returnPressed.connect(self.send_message)
        self.send_button=QPushButton("SEND  ➤"); self.send_button.clicked.connect(self.send_message)
        composer.addWidget(self.input,1); composer.addWidget(self.send_button); layout.addLayout(composer)
        footer=QLabel("LOCAL WAKE WORD  •  CLOUD STT / LLM / TTS AFTER ACTIVATION")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter); footer.setStyleSheet("color:#58758B;font-size:10px;letter-spacing:1px")
        layout.addWidget(footer); self.setCentralWidget(root)

    def _build_tray(self):
        self.tray=QSystemTrayIcon(self); self.tray.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)); self.tray.setToolTip("JARVIS AI — local wake-word assistant")
        menu=QMenu(); show=QAction("Open JARVIS",self); show.triggered.connect(self.show_and_raise); menu.addAction(show)
        self.startup_action=QAction("Start with Windows",self); self.startup_action.setCheckable(True)
        self.startup_action.setChecked(self.startup.is_enabled()); self.startup_action.toggled.connect(self.startup.set_enabled); menu.addAction(self.startup_action)
        self.pause_action=QAction("Pause wake-word listening",self); self.pause_action.triggered.connect(self.toggle_wake_listener); menu.addAction(self.pause_action)
        menu.addSeparator(); quit_action=QAction("Exit JARVIS",self); quit_action.triggered.connect(self.shutdown); menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.show_and_raise() if reason==QSystemTrayIcon.ActivationReason.Trigger else None)
        if QSystemTrayIcon.isSystemTrayAvailable(): self.tray.show()

    @Slot()
    def show_and_raise(self):
        self.show(); self.raise_(); self.activateWindow()
    def _set_status(self,value): self.status.setText(value.upper())

    def _start_wake_listener(self):
        if self._shutting_down or self._wake_thread is not None or self._active_thread is not None: return
        self._wake_stop.clear(); thread=QThread(self); worker=WakeWordWorker(self._wake_stop)
        worker.moveToThread(thread); thread.started.connect(worker.run)
        worker.detected.connect(self._on_wake_detected); worker.failed.connect(self._on_wake_error)
        worker.finished.connect(thread.quit); thread.finished.connect(self._on_wake_thread_finished)
        self._wake_thread,self._wake_worker=thread,worker
        self.pause_action.setText("Pause wake-word listening"); self._set_status("Listening locally for Hey Jarvis"); self.orb.setText("◉")
        thread.start()

    @Slot()
    def _on_wake_detected(self):
        self._voice_pending=True; self._set_status("Wake word detected"); self.orb.setText("◌"); self.show_and_raise()
        self.tray.showMessage("JARVIS AI","Wake word detected. Speak your command.",QSystemTrayIcon.MessageIcon.Information,2000)

    @Slot(str)
    def _on_wake_error(self,error):
        self._set_status("Wake-word unavailable")
        self.chat.append(f"<p style='color:#FF9A9A'><b>WAKE WORD</b><br>{self._escape(error)}</p>")

    @Slot()
    def _on_wake_thread_finished(self):
        if self._wake_worker: self._wake_worker.deleteLater()
        if self._wake_thread: self._wake_thread.deleteLater()
        self._wake_worker=self._wake_thread=None
        if self._voice_pending and not self._shutting_down: self._start_voice_command()
        elif not self._shutting_down and not self._wake_stop.is_set(): self._set_status("Wake-word listener stopped")

    def _start_voice_command(self):
        self._voice_pending=False
        if self.client is None or not self.settings.deepgram_api_key:
            self._on_error("Add LLM_BASE_URL, LLM_API_KEY, LLM_MODEL and DEEPGRAM_API_KEY to .env for voice conversations.")
            self._start_wake_listener(); return
        self._set_status("Speak now — recording for 6 seconds")
        self.chat.append("<p style='color:#70D6B2'><b>JARVIS</b><br>I'm listening. Speak now.</p>")
        self._start_worker(VoiceCommandWorker(self.settings,self.client,self.messages.copy()), voice=True)

    def _start_worker(self,worker,voice=False):
        thread=QThread(self); worker.moveToThread(thread); thread.started.connect(worker.run)
        if voice:
            worker.finished.connect(self._on_voice_reply)
        else:
            worker.finished.connect(self._on_reply)
        worker.failed.connect(self._on_error)
        worker.finished.connect(thread.quit); worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater); thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._after_worker)
        self._active_thread,self._active_worker=thread,worker
        thread.start()

    @Slot()
    def _after_worker(self):
        self._active_thread=self._active_worker=None
        self.send_button.setEnabled(True); self.orb.setText("◉")
        if not self._shutting_down: self._start_wake_listener()

    @Slot(str,str)
    def _on_voice_reply(self,transcript,reply):
        self.messages.extend([{"role":"user","content":transcript},{"role":"assistant","content":reply}])
        self.chat.append(f"<p style='color:#8DCBFF'><b>YOU (VOICE)</b><br>{self._escape(transcript)}</p>")
        self.chat.append(f"<p style='color:#DCEBFA'><b>JARVIS</b><br>{self._escape(reply)}</p>")
        self._set_status("Voice response complete")

    @Slot()
    def toggle_wake_listener(self):
        if self._wake_thread is not None:
            self._wake_stop.set(); self.pause_action.setText("Resume wake-word listening"); self._set_status("Wake-word listening paused")
        else: self._start_wake_listener()

    @Slot()
    def send_message(self):
        text=self.input.text().strip()
        if not text: return
        if self.client is None:
            QMessageBox.warning(self,"LLM not configured","Set LLM_BASE_URL, LLM_API_KEY and LLM_MODEL in .env, then restart."); return
        self.input.clear(); self.messages.append({"role":"user","content":text})
        self.chat.append(f"<p style='color:#8DCBFF'><b>YOU</b><br>{self._escape(text)}</p>")
        self.send_button.setEnabled(False); self._wake_stop.set(); self._set_status("Thinking")
        self._start_worker(ReplyWorker(self.client,self.messages.copy()))

    @staticmethod
    def _escape(value):
        return value.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("\n","<br>")

    @Slot(str)
    def _on_reply(self,reply):
        self.messages.append({"role":"assistant","content":reply})
        self.chat.append(f"<p style='color:#DCEBFA'><b>JARVIS</b><br>{self._escape(reply)}</p>"); self._set_status("Online")
    @Slot(str)
    def _on_error(self,error):
        self.chat.append(f"<p style='color:#FF9A9A'><b>ERROR</b><br>{self._escape(error)}</p>"); self._set_status("Connection error")

    def closeEvent(self,event):
        if self.tray.isVisible() and not self._shutting_down:
            event.ignore(); self.hide()
            self.tray.showMessage("JARVIS AI","Still running in the background. Say Hey Jarvis.",QSystemTrayIcon.MessageIcon.Information,1800)
        else: event.accept()

    @Slot()
    def shutdown(self):
        self._shutting_down=True; self._wake_stop.set(); self.tray.hide()
        if self._wake_thread and self._wake_thread.isRunning():
            self._wake_thread.quit(); self._wake_thread.wait(2500)
        from PySide6.QtWidgets import QApplication
        QApplication.quit()
