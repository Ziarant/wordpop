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
                self.assertEqual(str(first_popup.known_btn["state"]), "disabled")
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

    def test_mark_known_memory_tab_and_pack_presets(self) -> None:
        with tempfile.TemporaryDirectory() as home, patch.dict(
            os.environ, {"WORDPOP_HOME": home, "APPDATA": home}
        ):
            try:
                import tkinter as tk

                root = tk.Tk()
            except Exception as exc:  # pragma: no cover - depends on CI desktop
                self.skipTest(f"Tk is not available in this environment: {exc}")

            from wordpop.app import WordPopApp

            app = WordPopApp(root, initial_action="manual", enable_tray=False)
            try:
                app.settings.sound_enabled = False
                app.start_session(force=True, manual=True)
                self._pump(root, 0.35)
                popup = app.popup
                self.assertIsNotNone(popup)
                word_key = popup.entry.key
                popup._mark_known()
                self._pump(root, 0.25)
                self.assertTrue(popup.marked_known)
                self.assertTrue(popup.answered)
                self.assertEqual(app.session["known"], 1)
                self.assertEqual(app.session["answered"], 1)
                record = app.storage.get_progress(word_key)
                self.assertIsNotNone(record)
                self.assertTrue(record.known)
                self.assertEqual(record.box, 4)
                self.assertEqual(record.times_seen, 0)

                popup._next()
                self._pump(root, 0.15)
                guard = 0
                while app.popup is not None and hasattr(app.popup, "question"):
                    current = app.popup
                    if not current.answered:
                        current._choose(current.question.correct_index)
                        self._pump(root, 0.04)
                    current._next()
                    self._pump(root, 0.05)
                    guard += 1
                    self.assertLess(guard, 20)
                self._pump(root, 0.25)
                summary = app.popup
                self.assertEqual(type(summary).__name__, "SummaryPopup")
                self.assertEqual(summary.correct, 4)
                self.assertEqual(summary.known, 1)
                self.assertEqual(summary.total, 5)
                self.assertEqual(summary.graded, 4)

                app._summary_done()
                self._pump(root, 0.05)
                app.open_settings()
                self._pump(root, 0.45)
                window = app.settings_window
                self.assertIsNotNone(window)
                self.assertEqual(len(window.memory_row_keys), 252)
                window.notebook.select(window.tab_memory)
                self._pump(root, 0.3)
                self.assertEqual(window.memory_values["known"].cget("text"), "1")

                self.assertIn(word_key, window.memory_row_keys)
                index = window.memory_row_keys.index(word_key)
                window.memory_listbox.selection_clear(0, tk.END)
                window.memory_listbox.selection_set(index)
                window._on_memory_select()
                self._pump(root, 0.2)
                self.assertEqual(window.memory_word_label.cget("text"), word_key)
                self.assertEqual(window.memory_status_label.cget("text"), "熟词")
                button_texts = [
                    child.cget("text")
                    for child in window.memory_action_holder.winfo_children()
                ]
                self.assertIn("移回学习", button_texts)
                self.assertGreater(len(window.memory_curve_canvas.find_all()), 5)

                window._toggle_memory_known()
                self._pump(root, 0.2)
                restored = app.storage.get_progress(word_key)
                self.assertFalse(restored.known)
                self.assertEqual(restored.box, 1)
                self.assertEqual(window.memory_status_label.cget("text"), "待复习")
                self.assertEqual(window.memory_values["known"].cget("text"), "0")

                window.memory_search_var.set("abandon")
                window._on_memory_filter_change()
                self._pump(root, 0.1)
                self.assertEqual(window.memory_row_keys, ["abandon"])
                window.memory_search_var.set("")
                window.memory_filter_var.set("熟词")
                window._on_memory_filter_change()
                self._pump(root, 0.1)
                self.assertEqual(window.memory_row_keys, [])
                self.assertEqual(window.memory_word_label.cget("text"), "没有符合条件的词")
                window.memory_filter_var.set("全部词汇")
                window._on_memory_filter_change()
                self._pump(root, 0.1)
                self.assertEqual(len(window.memory_row_keys), 252)

                window.notebook.select(window.tab_packs)
                window._apply_pack_preset(("cet4",))
                self._pump(root, 0.15)
                self.assertEqual(window.draft.enabled_packs, ["cet4"])
                self.assertIn("20 词", window.pool_count_label.cget("text"))
                window._apply_pack_preset(("cet4", "cet6", "kaoyan"))
                self._pump(root, 0.15)
                self.assertEqual(
                    window.draft.enabled_packs, ["cet4", "cet6", "kaoyan"]
                )
                self.assertIn("60 词", window.pool_count_label.cget("text"))
                window.cancel()
                self._pump(root, 0.2)
            finally:
                if not app._closing:
                    app.quit()


if __name__ == "__main__":
    unittest.main()
