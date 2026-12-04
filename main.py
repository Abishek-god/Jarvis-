"""JARVIS AI desktop application entry point."""
import sys
from PySide6.QtWidgets import QApplication
from jarvis.config import load_settings
from jarvis.startup import WindowsStartup
from jarvis.window import JarvisWindow

def main() -> int:
    settings = load_settings()
    app = QApplication(sys.argv)
    app.setApplicationName(settings.app_name)
    app.setOrganizationName("JARVIS AI")
    app.setQuitOnLastWindowClosed(False)
    startup = WindowsStartup(settings.app_name)
    startup.ensure_first_run_default()
    window = JarvisWindow(settings, startup=startup)
    if "--background" not in sys.argv:
        window.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
