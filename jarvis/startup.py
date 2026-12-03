"""Per-user Windows startup registration."""
from __future__ import annotations
import sys
from pathlib import Path
from PySide6.QtCore import QSettings

class WindowsStartup:
    RUN_KEY = r"Software\\Microsoft\\Windows\\CurrentVersion\\Run"
    def __init__(self, app_name: str) -> None:
        self.app_name = app_name
        self.settings = QSettings("JARVIS AI", app_name)
    def ensure_first_run_default(self) -> None:
        if not self.settings.contains("startup_configured"):
            self.set_enabled(True)
            self.settings.setValue("startup_configured", True)
    def is_enabled(self) -> bool:
        if sys.platform != "win32": return False
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.RUN_KEY) as key:
                winreg.QueryValueEx(key, self.app_name)
                return True
        except OSError: return False
    def set_enabled(self, enabled: bool) -> None:
        if sys.platform != "win32": return
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, self.RUN_KEY) as key:
            if enabled:
                exe = Path(sys.executable)
                pythonw = exe.with_name("pythonw.exe")
                launcher = pythonw if pythonw.exists() else exe
                script = Path(sys.argv[0]).resolve()
                winreg.SetValueEx(key, self.app_name, 0, winreg.REG_SZ,
                                  f'"{launcher}" "{script}" --background')
            else:
                try: winreg.DeleteValue(key, self.app_name)
                except FileNotFoundError: pass
        self.settings.setValue("startup_configured", True)
