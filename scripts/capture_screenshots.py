#!/usr/bin/env python3
"""Regenerate the README screenshots from the real Tk windows.

Developer-only dependency: Pillow 11+ on Windows.  The application itself has
no third-party runtime dependencies.  The data directory is isolated in a
temporary folder and an explicit synthetic path placeholder is displayed.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"


def main() -> int:
    if sys.platform != "win32":
        print("真实窗口截图需要在 Windows 上生成。", file=sys.stderr)
        return 2
    try:
        from PIL import ImageGrab
    except ImportError:
        print("缺少 Pillow。请运行：python -m pip install pillow", file=sys.stderr)
        return 2
    home = tempfile.mkdtemp(prefix="wordpop-screens-")
    os.environ["APPDATA"] = home
    os.environ.pop("WORDPOP_HOME", None)
    sys.path.insert(0, str(ROOT))

    import tkinter as tk

    from wordpop.app import WordPopApp
    from wordpop.storage import half_life_days

    OUT.mkdir(parents=True, exist_ok=True)
    root = tk.Tk()
    app = WordPopApp(root, initial_action="manual", enable_tray=False)
    app.settings.sound_enabled = False

    def pump(seconds: float = 0.3) -> None:
        end = time.time() + seconds
        while time.time() < end:
            root.update()
            time.sleep(0.015)

    def grab(win: tk.Misc, name: str) -> None:
        pump(0.25)
        win.update_idletasks()
        image = ImageGrab.grab(window=win.winfo_id())
        image.save(OUT / name)
        print(f"captured {name} {image.size}")

    try:
        app.start_session(force=True, manual=True)
        pump(0.45)
        grab(app.popup.win, "quiz-question.png")
        wrong = (app.popup.question.correct_index + 1) % 4
        app.popup._choose(wrong)
        pump(0.35)
        grab(app.popup.win, "quiz-feedback.png")
        while app.popup is not None and hasattr(app.popup, "question"):
            popup = app.popup
            if not popup.answered:
                popup._choose(popup.question.correct_index)
                pump(0.08)
            popup._next()
            pump(0.12)
        pump(0.4)
        grab(app.popup.win, "quiz-summary.png")
        app._summary_done()
        pump(0.04)

        # A second (partial) session demonstrates the one-click "known word"
        # action; it is closed early so the settings screenshots also show a
        # mix of learning and known words.
        app.start_session(force=True, manual=True)
        pump(0.4)
        app.popup._mark_known()
        pump(0.3)
        grab(app.popup.win, "quiz-known.png")
        app.popup.close()
        pump(0.12)
        app.open_settings()
        pump(0.6)
        settings_window = app.settings_window
        grab(settings_window.win, "settings-packs.png")
        settings_window.notebook.select(settings_window.tab_stats)
        pump(0.3)
        grab(settings_window.win, "settings-stats.png")
        settings_window.notebook.select(settings_window.tab_schedule)
        pump(0.3)
        grab(settings_window.win, "settings-schedule.png")
        settings_window.notebook.select(settings_window.tab_memory)
        pump(0.35)
        progress = app.storage.all_progress()
        best_key = None
        best_half_life = -1.0
        for key in settings_window.memory_row_keys:
            item = progress.get(key)
            if item is None or item.known:
                continue
            value = half_life_days(item)
            if value > best_half_life:
                best_key, best_half_life = key, value
        if best_key in settings_window.memory_row_keys:
            index = settings_window.memory_row_keys.index(best_key)
            settings_window.memory_listbox.selection_clear(0, tk.END)
            settings_window.memory_listbox.selection_set(index)
            settings_window.memory_listbox.activate(index)
            settings_window.memory_listbox.see(index)
            settings_window._on_memory_select()
            pump(0.25)
        grab(settings_window.win, "settings-memory.png")
    finally:
        if not app._closing:
            app.quit()
    print("All screenshots regenerated in", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
