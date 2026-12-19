from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent.parent


@unittest.skipUnless(sys.platform == "win32", "Windows Tk smoke test")
class WindowsUiSmokeTests(unittest.TestCase):
    def _pump(self, root, seconds: float = 0.15) -> None:
        import tkinter as tk

        end = time.time() + seconds
        while time.time() < end:
            try:
                root.update()
            except tk.TclError:
                return
            time.sleep(0.01)

    def test_session_feedback_summary_and_settings_save(self) -> None:
        with tempfile.TemporaryDirectory() as home, patch.dict(
            os.environ, {"WORDPOP_HOME": home, "APPDATA": home}
        ):
            try:
                import tkinter as tk

                root = tk.Tk()
            except Exception as exc:  # pragma: no cover - depends on CI desktop
                self.skipTest(f"Tk is not available in this environment: {exc}")

            from wordpop.app import WordPopApp
            from wordpop.config import load_settings
            from wordpop.paths import custom_packs_dir

            app = WordPopApp(root, initial_action="manual", enable_tray=False)
            try:
                app.settings.sound_enabled = False
                app.start_session(force=True, manual=True)
                self._pump(root, 0.35)
                self.assertIsNotNone(app.popup)
                first_popup = app.popup
                question = app.current_question
                self.assertIsNotNone(question)
                self.assertEqual(len(question.options), 4)
                self.assertEqual(len(set(question.options)), 4)
                self.assertEqual(app.session["total"], 5)

                first_popup._choose(question.correct_index)
                self._pump(root, 0.2)
                self.assertTrue(first_popup.answered)
                self.assertEqual(app.session["answered"], 1)
                self.assertEqual(app.session["correct"], 1)
                progress = app.storage.get_progress(question.entry.key)
                self.assertIsNotNone(progress)
                self.assertEqual(progress.box, 1)

                first_popup._next()
                self._pump(root, 0.15)
                self.assertIsNot(app.popup, first_popup)

                # Finish the remaining questions with correct answers, then
                # advance from the final feedback to the summary.
                guard = 0
                while app.popup is not None and hasattr(app.popup, "question"):
                    popup = app.popup
                    if not popup.answered:
                        popup._choose(popup.question.correct_index)
                        self._pump(root, 0.04)
                    popup._next()
                    self._pump(root, 0.05)
                    guard += 1
                    self.assertLess(guard, 20)
                self._pump(root, 0.25)
                self.assertEqual(type(app.popup).__name__, "SummaryPopup")
                self.assertEqual(app.popup.correct, 5)
                self.assertEqual(app.popup.total, 5)

                app._summary_done()
                self._pump(root, 0.05)
                app.open_settings()
                self._pump(root, 0.4)
                window = app.settings_window
                self.assertIsNotNone(window)
                window.notebook.select(window.tab_stats)
                self._pump(root, 0.15)
                self.assertEqual(window.stat_values["attempts"].cget("text"), "5")
                self.assertEqual(window.stat_values["accuracy"].cget("text"), "100%")
                window.notebook.select(window.tab_packs)

                # Import through the same callback used by the file picker.
                with patch(
                    "wordpop.ui.settings_window.filedialog.askopenfilename",
                    return_value=str(ROOT / "examples" / "custom-pack.json"),
                ):
                    window._import_pack()
                self._pump(root, 0.1)
                self.assertEqual(len(window.pending_packs), 1)
                imported_id = next(iter(window.pending_packs))
                self.assertIn(imported_id, window.draft.enabled_packs)

                window._apply_preset(("B1", "B2"))
                window.session_var.set("4")
                window.interval_var.set("15")
                window.snooze_var.set("5")
                window.position_var.set("center")
                window.topmost_var.set(False)
                window.sound_var.set(False)
                with patch("wordpop.app.set_launch_at_login", return_value=None):
                    window._save()
                self._pump(root, 0.25)

                saved = load_settings()
                self.assertEqual(saved.session_size, 4)
                self.assertEqual(saved.interval_minutes, 15)
                self.assertEqual(saved.snooze_minutes, 5)
                self.assertEqual(saved.levels, ["B1", "B2"])
                self.assertEqual(saved.popup_position, "center")
                self.assertFalse(saved.always_on_top)
                self.assertFalse(saved.sound_enabled)
                self.assertIn(imported_id, saved.enabled_packs)
                self.assertEqual(len(saved.custom_packs), 1)
                self.assertTrue((custom_packs_dir() / f"{imported_id}.json").exists())
                self.assertEqual(app.popup, None)
            finally:
                if not app._closing:
                    app.quit()


if __name__ == "__main__":
    unittest.main()

