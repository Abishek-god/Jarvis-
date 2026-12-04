"""JARVIS UI: continuous voice turns, local barge-in, and SQLite history."""
from __future__ import annotations
import threading
from PySide6.QtCore import QObject, QThread, Signal, Slot, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QMenu, QPushButton, QSystemTrayIcon, QTextBrowser,
    QVBoxLayout, QWidget, QStyle)
from jarvis.config import Settings
from jarvis.llm import LLMClient, LLMConfigurationError
from jarvis.memory import ConversationMemory
from jarvis.speech import DeepgramSpeech
from jarvis.startup import WindowsStartup
from jarvis.wakeword import WakeWordWorker

SYSTEM_PROMPT = ("You are JARVIS AI, a concise and helpful Windows desktop assistant. "
                 "Never claim a computer action happened unless a verified tool performed it.")


class ApprovalBridge(QObject):
    """Ask for action approval on the GUI thread, even when the agent runs in a worker."""
    request = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.request.connect(self._show_dialog)

    def approve(self, details: str) -> bool:
        completed = threading.Event()
        result = {"approved": False}
        self.request.emit(details, (completed, result))
        # A missing/stalled UI must never leave the agent authorized.
        if not completed.wait(180):
            return False
        return result["approved"]

    @Slot(str, object)
    def _show_dialog(self, details, response):
        completed, result = response
        try:
            dialog = QMessageBox()
            dialog.setIcon(QMessageBox.Icon.Warning)
            dialog.setWindowTitle("JARVIS — Action approval")
            dialog.setText("JARVIS is requesting permission to perform this action.")
            dialog.setInformativeText(details)
            dialog.setStandardButtons(
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            dialog.setDefaultButton(QMessageBox.StandardButton.No)
            dialog.setEscapeButton(QMessageBox.StandardButton.No)
            result["approved"] = dialog.exec() == QMessageBox.StandardButton.Yes
        except Exception:
            result["approved"] = False
        finally:
            completed.set()


class ReplyWorker(QObject):
    finished = Signal(str)
    failed = Signal(str)
    def __init__(self, client, messages, approval_callback=None):
        super().__init__()
        self.client, self.messages = client, messages
        self.approval_callback = approval_callback
    @Slot()
    def run(self):
        try: self.finished.emit(self.client.reply(self.messages, approval_callback=self.approval_callback))
        except Exception as exc: self.failed.emit(f"LLM request failed: {exc}")

class VoiceSessionWorker(QObject):
    turn = Signal(str, str)
    status = Signal(str)
    failed = Signal(str)
    finished = Signal()
    def __init__(self, settings, client, memory, initial_messages, approval_callback=None):
        super().__init__()
        self.settings, self.client, self.memory = settings, client, memory
        self.messages = initial_messages
        self.approval_callback = approval_callback
        self.stop_event = threading.Event()
        self.interrupt_event = threading.Event()
    def stop(self):
        self.stop_event.set()
        self.interrupt_event.set()
    @Slot()
    def run(self):
        try:
            speech = DeepgramSpeech(self.settings.deepgram_api_key, self.settings.llm_timeout_seconds)
            self.status.emit("Listening — speak naturally")
            while not self.stop_event.is_set():
                transcript = speech.record_utterance(stop_event=self.stop_event)
                if self.stop_event.is_set() or transcript is None:
                    break
                if not transcript.strip():
                    continue
                self.memory.add("user", transcript)
                self.messages.append({"role":"user","content":transcript})
                self.status.emit("Thinking")
                answer = self.client.reply(self.messages, approval_callback=self.approval_callback)
                self.memory.add("assistant", answer)
                self.messages.append({"role":"assistant","content":answer})
                self.turn.emit(transcript, answer)
                self.status.emit("Speaking — say Hey Jarvis to interrupt")
                self.interrupt_event.clear()
                interrupted = speech.speak(answer, interrupt_event=self.interrupt_event)
                if interrupted:
                    self.status.emit("Interrupted — listening for your next instruction")
                    # The wake phrase is a barge-in control; the following utterance is captured next.
            self.status.emit("Voice session ended")
        except Exception as exc:
            self.failed.emit(f"Voice session failed: {exc}")
        finally:
            self.finished.emit()

class JarvisWindow(QMainWindow):
    def __init__(self, settings: Settings, startup: WindowsStartup | None = None):
        super().__init__()
        self.settings, self.startup = settings, startup or WindowsStartup(settings.app_name)
        self.client = None
        self.approvals = ApprovalBridge(self)
        self.memory = ConversationMemory()
        self.messages = [{"role":"system","content":SYSTEM_PROMPT}] + self.memory.recent(24)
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
        self._render_history()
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
        intro=QLabel("Say “Hey Jarvis” to start a conversation. Say it again while Jarvis speaks to interrupt.")
        intro.setAlignment(Qt.AlignmentFlag.AlignCenter); intro.setStyleSheet("color:#91AFC4;font-size:13px")
        layout.addWidget(intro)
        self.chat=QTextBrowser(); self.chat.setOpenExternalLinks(True); layout.addWidget(self.chat,1)
        composer=QHBoxLayout(); self.input=QLineEdit(); self.input.setPlaceholderText("Message JARVIS AI...")
        self.input.returnPressed.connect(self.send_message)
        self.send_button=QPushButton("SEND  ➤"); self.send_button.clicked.connect(self.send_message)
        composer.addWidget(self.input,1); composer.addWidget(self.send_button); layout.addLayout(composer)
        footer=QLabel("LOCAL WAKE WORD + LOCAL MEMORY  •  CLOUD STT / LLM / TTS")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter); footer.setStyleSheet("color:#58758B;font-size:10px;letter-spacing:1px")
        layout.addWidget(footer); self.setCentralWidget(root)

    def _build_tray(self):
        self.tray=QSystemTrayIcon(self); self.tray.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
        self.tray.setToolTip("JARVIS AI — always-on assistant")
        menu=QMenu(); show=QAction("Open JARVIS",self); show.triggered.connect(self.show_and_raise); menu.addAction(show)
        self.startup_action=QAction("Start with Windows",self); self.startup_action.setCheckable(True)
        self.startup_action.setChecked(self.startup.is_enabled()); self.startup_action.toggled.connect(self.startup.set_enabled); menu.addAction(self.startup_action)
        self.pause_action=QAction("Pause wake-word listening",self); self.pause_action.triggered.connect(self.toggle_wake_listener); menu.addAction(self.pause_action)
        clear_action=QAction("Clear local conversation memory…",self); clear_action.triggered.connect(self.clear_memory); menu.addAction(clear_action)
        activity_action=QAction("View recent activity log",self); activity_action.triggered.connect(self.show_activity_log); menu.addAction(activity_action)
        menu.addSeparator(); quit_action=QAction("Exit JARVIS",self); quit_action.triggered.connect(self.shutdown); menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.show_and_raise() if reason==QSystemTrayIcon.ActivationReason.Trigger else None)
        if QSystemTrayIcon.isSystemTrayAvailable(): self.tray.show()

    def _render_history(self):
        self.chat.clear()
        self.chat.append("<h3 style='color:#67D9FF'>JARVIS AI</h3><p>Conversation history is stored locally on this PC. Say “Hey Jarvis” to begin.</p>")
        for item in self.messages:
            if item["role"]=="user":
                self.chat.append(f"<p style='color:#8DCBFF'><b>YOU</b><br>{self._escape(item['content'])}</p>")
            elif item["role"]=="assistant":
                self.chat.append(f"<p style='color:#DCEBFA'><b>JARVIS</b><br>{self._escape(item['content'])}</p>")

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
        self.pause_action.setText("Pause wake-word listening")
        self._set_status("Listening locally for Hey Jarvis"); self.orb.setText("◉"); thread.start()

    @Slot()
    def _on_wake_detected(self):
        self._voice_pending=True; self._set_status("Wake word detected"); self.orb.setText("◌"); self.show_and_raise()
        self.tray.showMessage("JARVIS AI","I'm listening. Speak naturally; say Hey Jarvis while I speak to interrupt.",QSystemTrayIcon.MessageIcon.Information,2500)

    @Slot(str)
    def _on_wake_error(self,error):
        self._set_status("Wake-word unavailable")
        self.chat.append(f"<p style='color:#FF9A9A'><b>WAKE WORD</b><br>{self._escape(error)}</p>")

    @Slot()
    def _on_wake_thread_finished(self):
        if self._wake_worker: self._wake_worker.deleteLater()
        if self._wake_thread: self._wake_thread.deleteLater()
        self._wake_worker=self._wake_thread=None
        if self._voice_pending and not self._shutting_down: self._start_voice_session()
        elif not self._shutting_down and not self._wake_stop.is_set(): self._set_status("Wake-word listener stopped")

    def _start_voice_session(self):
        self._voice_pending=False
        if self.client is None or not self.settings.deepgram_api_key:
            self._on_error("Add LLM_BASE_URL, LLM_API_KEY, LLM_MODEL and DEEPGRAM_API_KEY to .env for voice conversations.")
            self._start_wake_listener(); return
        self._set_status("Voice conversation active"); self.orb.setText("◌")
        worker=VoiceSessionWorker(
            self.settings, self.client, self.memory, self.messages.copy(),
            approval_callback=self.approvals.approve,
        )
        self._start_worker(worker,voice=True)

    def _start_worker(self,worker,voice=False):
        thread=QThread(self); worker.moveToThread(thread); thread.started.connect(worker.run)
        if voice:
            worker.turn.connect(self._on_voice_turn); worker.status.connect(self._set_status)
            worker.failed.connect(self._on_error); worker.finished.connect(thread.quit)
        else:
            worker.finished.connect(self._on_reply); worker.failed.connect(self._on_error)
            worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater); thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._after_worker)
        self._active_thread,self._active_worker=thread,worker; thread.start()

    @Slot(str,str)
    def _on_voice_turn(self,transcript,reply):
        self.messages.extend([{"role":"user","content":transcript},{"role":"assistant","content":reply}])
        self.chat.append(f"<p style='color:#8DCBFF'><b>YOU (VOICE)</b><br>{self._escape(transcript)}</p>")
        self.chat.append(f"<p style='color:#DCEBFA'><b>JARVIS</b><br>{self._escape(reply)}</p>")

    @Slot()
    def _after_worker(self):
        self._active_thread=self._active_worker=None
        self.send_button.setEnabled(True); self.orb.setText("◉")
        if not self._shutting_down: self._start_wake_listener()

    @Slot()
    def toggle_wake_listener(self):
        if self._wake_thread is not None:
            self._wake_stop.set(); self.pause_action.setText("Resume wake-word listening"); self._set_status("Wake-word listening paused")
        elif self._active_thread is None: self._start_wake_listener()

    @Slot()
    def send_message(self):
        text=self.input.text().strip()
        if not text: return
        if self.client is None:
            QMessageBox.warning(self,"LLM not configured","Set LLM_BASE_URL, LLM_API_KEY and LLM_MODEL in .env, then restart."); return
        self.input.clear(); self.messages.append({"role":"user","content":text}); self.memory.add("user",text)
        self.chat.append(f"<p style='color:#8DCBFF'><b>YOU</b><br>{self._escape(text)}</p>")
        self.send_button.setEnabled(False); self._wake_stop.set(); self._set_status("Thinking")
        self._start_worker(ReplyWorker(
            self.client, self.messages.copy(), approval_callback=self.approvals.approve
        ))

    @staticmethod
    def _escape(value):
        return value.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("\n","<br>")

    @Slot(str)
    def _on_reply(self,reply):
        self.messages.append({"role":"assistant","content":reply}); self.memory.add("assistant",reply)
        self.chat.append(f"<p style='color:#DCEBFA'><b>JARVIS</b><br>{self._escape(reply)}</p>"); self._set_status("Online")

    @Slot(str)
    def _on_error(self,error):
        self.chat.append(f"<p style='color:#FF9A9A'><b>ERROR</b><br>{self._escape(error)}</p>"); self._set_status("Connection error")

    @Slot()
    def show_activity_log(self):
        try:
            from jarvis.activity import recent
            events = recent(40)
            if not events:
                body = "No computer-use activity has been recorded yet."
            else:
                lines = []
                for item in events:
                    target = item["target"]
                    target_text = ", ".join(f"{k}={v}" for k, v in target.items())
                    lines.append(f'{item["created_at"]}  |  {item["status"]}  |  {item["tool"]}  |  {target_text}  |  {item["summary"]}')
                body = "\n".join(lines)
            QMessageBox.information(self, "JARVIS — Recent activity", body)
        except Exception as exc:
            QMessageBox.warning(self, "Activity log unavailable", str(exc))

    @Slot()
    def clear_memory(self):
        choice=QMessageBox.question(self,"Clear local memory","Permanently delete JARVIS conversation history stored on this PC?")
        if choice==QMessageBox.StandardButton.Yes:
            self.memory.clear()
            self.messages=[{"role":"system","content":SYSTEM_PROMPT}]
            self._render_history(); self._set_status("Local conversation memory cleared")

    def closeEvent(self,event):
        if self.tray.isVisible() and not self._shutting_down:
            event.ignore(); self.hide()
            self.tray.showMessage("JARVIS AI","Still running in the background. Say Hey Jarvis.",QSystemTrayIcon.MessageIcon.Information,1800)
        else: event.accept()

    @Slot()
    def shutdown(self):
        self._shutting_down=True; self._wake_stop.set()
        if self._active_worker and hasattr(self._active_worker,"stop"): self._active_worker.stop()
        self.tray.hide()
        if self._wake_thread and self._wake_thread.isRunning():
            self._wake_thread.quit(); self._wake_thread.wait(2500)
        if self._active_thread and self._active_thread.isRunning():
            self._active_thread.quit(); self._active_thread.wait(2500)
        from PySide6.QtWidgets import QApplication
        QApplication.quit()
