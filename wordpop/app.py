"""Application orchestration: tray, scheduling, sessions and persistence."""

from __future__ import annotations

import os
import queue
import random
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox
from typing import Dict, List, Optional

from .autostart import set_launch_at_login
from .config import Settings, load_settings, save_settings
from .models import TARGET_LEVELS, WordEntry, WordPack
from .packs import (
    PackValidationError,
    delete_custom_pack_file,
    load_all_packs,
    save_custom_pack,
)
from .quiz import Question, QuizUnavailable, build_pool, grade, make_question
from .storage import Storage
from .ui.popup import QuizPopup, SummaryPopup
from .ui.settings_window import SettingsWindow
from .ui.theme import set_app_icon, setup_styles
from .ui.tray import TrayIcon


class WordPopApp:
    def __init__(
        self,
        root: tk.Tk,
        initial_action: str = "default",
        enable_tray: bool = True,
    ) -> None:
        self.root = root
        self.root.withdraw()
        try:
            setup_styles(root)
            set_app_icon(root)
        except tk.TclError:
            pass

        self.settings: Settings = load_settings()
        self.storage = Storage()
        self.all_packs: List[WordPack] = []
        self.pack_warnings: List[str] = []
        self.pool: List[WordEntry] = []
        self.support_pool: List[WordEntry] = []
        self._reload_pool()

        self.popup = None
        self.settings_window: Optional[SettingsWindow] = None
        self.tray: Optional[TrayIcon] = None
        self.has_tray = False
        self.commands: "queue.Queue[str]" = queue.Queue()
        self.session: Optional[Dict[str, object]] = None
        self.current_question: Optional[Question] = None
        self.rng = random.Random()
        self.paused = False
        self._closing = False
        self.next_popup_at = time.time() + 2.2
        self._tick_id: Optional[str] = None

        if enable_tray:
            self._start_tray()
        self.root.after(180, self._tick)
        if initial_action == "settings":
            self.root.after(160, self.open_settings)
        elif initial_action == "quiz":
            self.root.after(280, lambda: self.start_session(force=True, manual=True))
        elif not self.has_tray and initial_action == "default":
            self.root.after(160, self.open_settings)

    # -- tray and scheduling ------------------------------------------------

    def _start_tray(self) -> None:
        if os.name != "nt":
            return
        tray = TrayIcon(self.commands, lambda: self.paused)
        if tray.start():
            self.tray = tray
            self.has_tray = True
        else:
            self.tray = None
            self.has_tray = False

    def _poll_commands(self) -> None:
        while True:
            try:
                command = self.commands.get_nowait()
            except queue.Empty:
                return
            if self._closing:
                continue
            if command == "quiz":
                self.start_session(force=True, manual=True)
            elif command == "settings":
                self.open_settings()
            elif command == "pause":
                self.toggle_pause()
            elif command == "quit":
                self.quit()

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        if not self.paused and self.settings.reminders_enabled:
            self.next_popup_at = time.time() + 1.0

    def _tick(self) -> None:
        if self._closing:
            return
        self._poll_commands()
        if self._closing:
            return
        now = time.time()
        if (
            self.settings.reminders_enabled
            and not self.paused
            and self.popup is None
            and self.settings_window is None
            and now >= self.next_popup_at
        ):
            self.start_session(force=False, manual=False)
        try:
            self._tick_id = self.root.after(350, self._tick)
        except tk.TclError:
            pass

    def _idle_retry_seconds(self) -> int:
        return max(60, min(self.settings.interval_minutes * 60, 900))

    # -- sessions and quiz flow --------------------------------------------

    def _reload_pool(self) -> None:
        self.all_packs, self.pack_warnings = load_all_packs(self.settings)
        enabled = set(self.settings.enabled_packs)
        active = [pack for pack in self.all_packs if pack.id in enabled]
        self.pool = build_pool(active, self.settings.levels)
        # Quiz targets come only from the chosen packs/levels, while wrong
        # options (distractor glosses) may come from the whole loaded bank.
        self.support_pool = build_pool(self.all_packs, TARGET_LEVELS)

    def start_session(self, *, force: bool = False, manual: bool = False) -> None:
        if self._closing:
            return
        if self.popup is not None:
            try:
                self.popup.win.deiconify()
                self.popup.win.lift()
                self.popup.win.focus_force()
            except tk.TclError:
                pass
            return
        if not self.pool:
            self.next_popup_at = time.time() + self._idle_retry_seconds()
            if manual:
                parent = self.settings_window.win if self.settings_window else self.root
                messagebox.showinfo(
                    "WordPop",
                    "当前出题池里没有可用单词。\n请先在设置里启用词库，并至少选择一个难度。",
                    parent=parent,
                )
                self.open_settings()
            return
        entries = self.storage.select_session(
            self.pool,
            self.settings.session_size,
            force=bool(force or manual),
        )
        if not entries:
            self.next_popup_at = time.time() + self._idle_retry_seconds()
            if manual:
                parent = self.settings_window.win if self.settings_window else self.root
                messagebox.showinfo(
                    "WordPop",
                    "当前词库里没有需要练习的词。\n"
                    "可能这些词都已标为熟词；可在“设置 → 记忆曲线”中把词移回学习。",
                    parent=parent,
                )
            return
        self.session = {
            "entries": entries,
            "index": 0,
            "correct": 0,
            "known": 0,
            "answered": 0,
            "total": len(entries),
        }
        self._show_current_question()

    def _show_current_question(self) -> None:
        session = self.session
        if session is None:
            return
        index = int(session["index"])
        entries = session["entries"]
        total = int(session["total"])
        entry = entries[index]  # type: ignore[index]
        try:
            question = make_question(entry, self.support_pool, self.rng)
        except QuizUnavailable:
            self.session = None
            self.next_popup_at = time.time() + self._idle_retry_seconds()
            return
        self.current_question = question
        self.popup = QuizPopup(
            self.root,
            question,
            index,
            total,
            self.settings,
            on_submit=self._on_submit,
            on_mark_known=self._on_mark_known,
            on_next=self._advance,
            on_close=self._on_quiz_closed,
        )

    def _play_sound(self, correct: bool) -> None:
        if self._closing or not self.settings.sound_enabled:
            return
        try:
            import winsound

            winsound.MessageBeep(winsound.MB_OK if correct else winsound.MB_ICONASTERISK)
        except Exception:
            try:
                self.root.bell()
            except tk.TclError:
                pass

    def _on_submit(self, selected_index: int) -> Dict[str, object]:
        question = self.current_question
        session = self.session
        if question is None or session is None:
            return {"correct": False, "box": 0}
        correct = grade(question, selected_index)
        progress = self.storage.record_answer(question.entry.key, correct)
        session["answered"] = int(session["answered"]) + 1
        if correct:
            session["correct"] = int(session["correct"]) + 1
        if self.settings.sound_enabled:
            self.root.after(45, lambda ok=correct: self._play_sound(ok))
        return {
            "correct": correct,
            "box": progress.box,
            "correct_option": question.correct_option,
            "selected_option": question.options[selected_index],
        }

    def _on_mark_known(self) -> Dict[str, object]:
        question = self.current_question
        session = self.session
        if question is None or session is None:
            return {"box": 4}
        progress = self.storage.mark_known(question.entry.key)
        session["answered"] = int(session["answered"]) + 1
        session["known"] = int(session.get("known", 0)) + 1
        if self.settings.sound_enabled:
            self.root.after(45, lambda: self._play_sound(True))
        return {"box": progress.box}

    def _advance(self) -> None:
        popup = self.popup
        if popup is None:
            return
        self.popup = None
        popup.destroy()
        session = self.session
        if session is None:
            return
        session["index"] = int(session["index"]) + 1
        if int(session["index"]) >= int(session["total"]):
            self._show_summary()
        else:
            self._show_current_question()

    def _show_summary(self) -> None:
        session = self.session
        if session is None:
            return
        correct = int(session["correct"])
        known = int(session.get("known", 0))
        total = int(session["total"])
        self.session = None
        self.current_question = None
        self.next_popup_at = time.time() + self.settings.interval_minutes * 60
        self.popup = SummaryPopup(
            self.root,
            self.settings,
            correct,
            total,
            known=known,
            on_done=self._summary_done,
            on_again=self._summary_again,
        )

    def _summary_done(self) -> None:
        popup = self.popup
        self.popup = None
        if popup is not None:
            popup.destroy()
        self._ensure_control_surface()

    def _summary_again(self) -> None:
        popup = self.popup
        self.popup = None
        if popup is not None:
            popup.destroy()
        if not self._closing:
            self.root.after(
                50, lambda: self.start_session(force=True, manual=True) if not self._closing else None
            )

    def _on_quiz_closed(self) -> None:
        """User closed the quiz early (X / Esc), not via App._advance."""

        self.popup = None
        session = self.session
        now = time.time()
        if session is not None and int(session["answered"]) >= int(session["total"]):
            self.next_popup_at = now + self.settings.interval_minutes * 60
        else:
            self.next_popup_at = now + self.settings.snooze_minutes * 60
        self.session = None
        self.current_question = None
        self._ensure_control_surface()

    def _ensure_control_surface(self) -> None:
        """Without a usable tray, keep a settings window so the app is operable."""

        if (
            not self.has_tray
            and not self._closing
            and self.popup is None
            and self.settings_window is None
        ):
            try:
                self.root.after(80, self.open_settings)
            except tk.TclError:
                pass

    # -- settings -----------------------------------------------------------

    def open_settings(self) -> None:
        if self._closing:
            return
        if self.popup is not None:
            try:
                self.popup.win.deiconify()
                self.popup.win.lift()
                self.popup.win.focus_force()
            except tk.TclError:
                pass
            return
        if self.settings_window is not None:
            try:
                self.settings_window.win.deiconify()
                self.settings_window.win.lift()
                self.settings_window._focus()
                return
            except tk.TclError:
                self.settings_window = None
        self.settings_window = SettingsWindow(
            self.root,
            self.settings,
            self.all_packs,
            self.storage,
            self.pool,
            on_save=self._on_settings_save,
            on_close=self._on_settings_closed,
        )
        if self.pack_warnings:
            warnings = list(self.pack_warnings)
            self.pack_warnings = []
            self.root.after(
                220,
                lambda: messagebox.showwarning(
                    "词库加载提示",
                    "\n".join(warnings),
                    parent=self.settings_window.win if self.settings_window else self.root,
                ),
            )

    def _on_settings_closed(self) -> None:
        self.settings_window = None
        if not self.has_tray and not self._closing:
            self.quit()

    def _on_settings_save(
        self,
        draft: Settings,
        pending_packs: Dict[str, WordPack],
        removed_files: List[str],
    ) -> tuple:
        warnings: List[str] = []
        try:
            for pack in pending_packs.values():
                save_custom_pack(pack)
            save_settings(draft)
        except Exception as exc:
            return False, f"写入设置失败：{exc}"
        for filename in removed_files:
            try:
                delete_custom_pack_file(filename)
            except (PackValidationError, OSError) as exc:
                warnings.append(f"旧词库文件删除失败：{exc}")
        autostart_warning = set_launch_at_login(draft.launch_at_login)
        if autostart_warning:
            warnings.append(autostart_warning)
        self.settings = draft
        self.paused = False
        self._reload_pool()
        if self.pack_warnings:
            warnings.extend(self.pack_warnings)
        if self.settings.reminders_enabled:
            self.next_popup_at = min(self.next_popup_at, time.time() + 1.5)
        return True, "；".join(warnings)

    # -- shutdown -----------------------------------------------------------

    def quit(self) -> None:
        if self._closing:
            return
        self._closing = True
        if self._tick_id:
            try:
                self.root.after_cancel(self._tick_id)
            except tk.TclError:
                pass
            self._tick_id = None
        if self.popup is not None:
            try:
                self.popup.destroy()
            except Exception:
                pass
            self.popup = None
        if self.settings_window is not None:
            try:
                self.settings_window._destroy()
            except Exception:
                pass
            self.settings_window = None
        if self.tray is not None:
            self.tray.stop()
            self.tray = None
        try:
            self.storage.close()
        except Exception:
            pass
        try:
            self.root.quit()
            self.root.destroy()
        except tk.TclError:
            pass
