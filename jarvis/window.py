"""Initial futuristic JARVIS desktop chat window."""
from PySide6.QtCore import QObject, QThread, Signal, Slot, Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QTextBrowser, QVBoxLayout, QWidget,
)

from jarvis.config import Settings
from jarvis.llm import LLMClient, LLMConfigurationError


class ReplyWorker(QObject):
    finished = Signal(str)
    failed = Signal(str)

    def __init__(self, client: LLMClient, messages: list[dict[str, str]]) -> None:
        super().__init__()
        self.client = client
        self.messages = messages

    @Slot()
    def run(self) -> None:
        try:
            self.finished.emit(self.client.reply(self.messages))
        except Exception as exc:  # surfaced in the UI; never silently swallowed
            self.failed.emit(f"LLM request failed: {exc}")


class JarvisWindow(QMainWindow):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.client: LLMClient | None = None
        self.messages: list[dict[str, str]] = [
            {"role": "system", "content": "You are JARVIS AI, a concise and helpful Windows desktop assistant. Do not claim to have performed computer actions unless a verified tool actually performed them."}
        ]
        self._thread: QThread | None = None
        self.setWindowTitle(settings.app_name)
        self.resize(1120, 760)
        self.setMinimumSize(760, 560)
        self._build_ui()
        self._set_status("LLM configured" if settings.llm_configured else "Set up your .env file")

        if settings.llm_configured:
            try:
                self.client = LLMClient(settings)
            except LLMConfigurationError as exc:
                self._set_status(str(exc))

    def _build_ui(self) -> None:
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #071321; color: #DCEBFA; }
            QLabel#brand { color: #67D9FF; font-size: 25px; font-weight: 700; letter-spacing: 3px; }
            QLabel#status { color: #70D6B2; font-size: 12px; }
            QTextBrowser { background: #0B1C2D; border: 1px solid #183B56; border-radius: 14px; padding: 16px; color: #E2F2FF; font-size: 14px; }
            QLineEdit { background: #10263A; border: 1px solid #24516E; border-radius: 12px; padding: 14px; color: white; font-size: 14px; }
            QPushButton { background: #087EAA; border: 0; border-radius: 12px; padding: 13px 20px; color: white; font-weight: 700; }
            QPushButton:hover { background: #0B9ACB; }
            QPushButton:disabled { background: #34495A; color: #9BAAB5; }
        """)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        brand = QLabel("J A R V I S   A I")
        brand.setObjectName("brand")
        self.status = QLabel("INITIALIZING")
        self.status.setObjectName("status")
        header.addWidget(brand)
        header.addStretch()
        header.addWidget(self.status)
        layout.addLayout(header)

        self.orb = QLabel("◉")
        self.orb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.orb.setStyleSheet("color: #38CFFF; font-size: 66px; padding: 4px;")
        layout.addWidget(self.orb)

        intro = QLabel("Your desktop. Your voice. Your AI.")
        intro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        intro.setStyleSheet("color: #91AFC4; font-size: 14px;")
        layout.addWidget(intro)

        self.chat = QTextBrowser()
        self.chat.setOpenExternalLinks(True)
        self.chat.append("<h3 style='color:#67D9FF'>JARVIS AI</h3><p>Systems initialized. Configure your cloud LLM in <code>.env</code>, then send a message to begin.</p>")
        layout.addWidget(self.chat, 1)

        composer = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Message JARVIS AI...")
        self.input.returnPressed.connect(self.send_message)
        self.send_button = QPushButton("SEND  ➤")
        self.send_button.clicked.connect(self.send_message)
        composer.addWidget(self.input, 1)
        composer.addWidget(self.send_button)
        layout.addLayout(composer)

        footer = QLabel("VOICE ENGINE: NEXT MILESTONE  •  CLOUD LLM  •  LOCAL UI")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.setStyleSheet("color: #58758B; font-size: 10px; letter-spacing: 1px;")
        layout.addWidget(footer)
        self.setCentralWidget(root)

    def _set_status(self, value: str) -> None:
        self.status.setText(value.upper())

    @Slot()
    def send_message(self) -> None:
        text = self.input.text().strip()
        if not text:
            return
        if self.client is None:
            QMessageBox.warning(self, "LLM not configured", "Add LLM_BASE_URL, LLM_API_KEY and LLM_MODEL to your .env file, then restart JARVIS AI.")
            return

        self.input.clear()
        self.messages.append({"role": "user", "content": text})
        self.chat.append(f"<p style='color:#8DCBFF'><b>YOU</b><br>{self._escape(text)}</p>")
        self.send_button.setEnabled(False)
        self.orb.setText("◌")
        self._set_status("Thinking")

        self._thread = QThread(self)
        self.worker = ReplyWorker(self.client, self.messages.copy())
        self.worker.moveToThread(self._thread)
        self._thread.started.connect(self.worker.run)
        self.worker.finished.connect(self._on_reply)
        self.worker.failed.connect(self._on_error)
        self.worker.finished.connect(self._thread.quit)
        self.worker.failed.connect(self._thread.quit)
        self._thread.finished.connect(self.worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._restore_controls)
        self._thread.start()

    @staticmethod
    def _escape(value: str) -> str:
        return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")

    @Slot(str)
    def _on_reply(self, reply: str) -> None:
        self.messages.append({"role": "assistant", "content": reply})
        self.chat.append(f"<p style='color:#DCEBFA'><b>JARVIS</b><br>{self._escape(reply)}</p>")
        self._set_status("Online")

    @Slot(str)
    def _on_error(self, error: str) -> None:
        self.chat.append(f"<p style='color:#FF9A9A'><b>ERROR</b><br>{self._escape(error)}</p>")
        self._set_status("Connection error")

    @Slot()
    def _restore_controls(self) -> None:
        self.send_button.setEnabled(True)
        self.orb.setText("◉")
        self.input.setFocus()
