"""Optional Windows logon autostart via the current user's Run key."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "WordPop"


def startup_command() -> str:
    """Build the command written to HKCU Run (local machine only)."""

    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    interpreter = Path(sys.executable)
    pythonw = interpreter.with_name("pythonw.exe")
    if not pythonw.exists():
        pythonw = interpreter
    launcher = Path(__file__).resolve().parent.parent / "run_wordpop.py"
    return f'"{pythonw}" "{launcher}" --minimized'


def set_launch_at_login(enabled: bool) -> Optional[str]:
    """Apply the autostart preference.

    Returns a warning string when Windows cannot be updated; ``None`` means
    success.  Non-Windows platforms are a no-op so tests stay portable.
    """

    if os.name != "nt":
        return "当前系统不支持 Windows 开机自启"
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, startup_command())
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
    except OSError as exc:
        return f"无法更新开机自启：{exc}"
    return None


def is_launch_at_login_enabled() -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, VALUE_NAME)
            return True
    except OSError:
        return False

