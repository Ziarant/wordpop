"""The quiz and session-summary popup windows."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Dict, List, Optional

from ..config import Settings
from ..models import WordEntry
from ..quiz import Question
from ..storage import review_label
from .theme import (
    COLORS,
    en_font,
    font,
    make_button,
    place_window,
    work_area,
)


LETTERS = ("A", "B", "C", "D")
QUIZ_WIDTH = 640


def _brand_mark(parent: tk.Misc, bg: str) -> tk.Canvas:
    mark = tk.Canvas(parent, width=30, height=30, bg=bg, highlightthickness=0, bd=0)
    mark.create_oval(1, 1, 29, 29, fill=COLORS["primary"], outline=COLORS["primary"])
    mark.create_text(15, 15, text="W", fill=COLORS["white"], font=en_font(12, "bold"))
    return mark


class _PopupBase:
    width = QUIZ_WIDTH

    def __init__(self, root: tk.Misc, settings: Settings) -> None:
        self.root = root
        self.settings = settings
        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.configure(bg=COLORS["line"])
        self.win.attributes("-topmost", bool(settings.always_on_top))
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.shell = tk.Frame(self.win, bg=COLORS["bg"])
        self.shell.pack(fill="both", expand=True, padx=1, pady=1)
        self._closed = False
        self._drag_offset: Optional[tuple] = None

    def _make_header(self, trailing_text: str = "") -> tk.Frame:
        header = tk.Frame(self.shell, bg=COLORS["bg"])
        header.pack(fill="x", padx=24, pady=(18, 8))
        mark = _brand_mark(header, COLORS["bg"])
        mark.pack(side="left")
        brand = tk.Label(
            header,
            text="WORD POP",
            bg=COLORS["bg"],
            fg=COLORS["ink"],
            font=en_font(10, "bold"),
        )
        brand.pack(side="left", padx=(9, 0))
        close = tk.Button(
            header,
            text="×",
            command=self.close,
            font=en_font(16),
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            activebackground=COLORS["bg_alt"],
            activeforeground=COLORS["ink"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            width=2,
            cursor="hand2",
            takefocus=False,
        )
        close.pack(side="right")
        if trailing_text:
            progress = tk.Label(
                header,
                text=trailing_text,
                bg=COLORS["bg"],
                fg=COLORS["muted"],
                font=font(9),
            )
            progress.pack(side="right", padx=(0, 8))
        for widget in (header, mark, brand):
            self._bind_drag(widget)
        return header

    def _bind_drag(self, widget: tk.Misc) -> None:
        widget.bind("<ButtonPress-1>", self._start_drag, add="+")
        widget.bind("<B1-Motion>", self._drag, add="+")

    def _start_drag(self, event) -> None:
        self._drag_offset = (event.x_root - self.win.winfo_x(), event.y_root - self.win.winfo_y())

    def _drag(self, event) -> None:
        if not self._drag_offset:
            return
        left, top, right, bottom = work_area()
        x = min(max(left, event.x_root - self._drag_offset[0]), right - 80)
        y = min(max(top, event.y_root - self._drag_offset[1]), bottom - 60)
        self.win.geometry(f"+{x}+{y}")

    def _relayout(self) -> None:
        self.win.update_idletasks()
        height = max(self.shell.winfo_reqheight() + 2, 300)
        left, top, right, bottom = work_area()
        height = min(height, max(300, bottom - top - 12))
        place_window(self.win, self.width, height, self.settings.popup_position, margin=22)

    def _present(self) -> None:
        self._relayout()
        self.win.deiconify()
        self.win.lift()
        self.win.after(60, self._focus)

    def _focus(self) -> None:
        if self._closed:
            return
        try:
            self.win.focus_force()
        except tk.TclError:
            pass

    def destroy(self) -> None:
        """Close without invoking the user-close callback."""

        if self._closed:
            return
        self._closed = True
        try:
            self.win.destroy()
        except tk.TclError:
            pass

    def close(self) -> None:
        if self._closed:
            return
        self.destroy()
        self.on_close()


class QuizPopup(_PopupBase):
    def __init__(
        self,
        root: tk.Misc,
        question: Question,
        index: int,
        total: int,
        settings: Settings,
        on_submit: Callable[[int], Dict[str, object]],
        on_mark_known: Callable[[], Dict[str, object]],
        on_next: Callable[[], None],
        on_close: Callable[[], None],
    ) -> None:
        super().__init__(root, settings)
        self.question = question
        self.entry: WordEntry = question.entry
        self.index = index
        self.total = total
        self.on_submit = on_submit
        self.on_mark_known = on_mark_known
        self.on_next = on_next
        self.on_close = on_close
        self.answered = False
        self.marked_known = False
        self.selected_index: Optional[int] = None
        self.option_buttons: List[tk.Button] = []
        self._build()
        self.win.bind("<Key>", self._on_key)
        self._present()

    def _build(self) -> None:
        self._make_header(f"{self.index + 1} / {self.total}")
        body = tk.Frame(self.shell, bg=COLORS["bg"])
        body.pack(fill="x", padx=26)

        prompt_row = tk.Frame(body, bg=COLORS["bg"])
        prompt_row.pack(fill="x")
        tk.Label(
            prompt_row,
            text="选出意思最接近的英文解释",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=font(10),
        ).pack(side="left")
        tk.Label(
            prompt_row,
            text=f"{self.entry.pos_label} · {self.entry.pos}",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=font(9),
        ).pack(side="right", padx=(8, 0))
        tk.Label(
            prompt_row,
            text=self.entry.level,
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_text"],
            font=en_font(9, "bold"),
            padx=9,
            pady=2,
        ).pack(side="right")

        tk.Label(
            body,
            text=self.entry.word,
            bg=COLORS["bg"],
            fg=COLORS["ink"],
            font=en_font(36, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(2, 0))
        tk.Label(
            body,
            text="Which meaning is closest to this word?",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=en_font(10),
            anchor="w",
        ).pack(fill="x", pady=(0, 11))

        options_frame = tk.Frame(body, bg=COLORS["bg"])
        options_frame.pack(fill="x")
        self.options_frame = options_frame
        for idx, option in enumerate(self.question.options):
            button = tk.Button(
                options_frame,
                text=f"{LETTERS[idx]}      {option}",
                command=lambda i=idx: self._choose(i),
                font=font(11),
                bg=COLORS["card"],
                fg=COLORS["ink"],
                activebackground="#F0F8F4",
                activeforeground=COLORS["ink"],
                disabledforeground=COLORS["muted"],
                relief="flat",
                overrelief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground=COLORS["line"],
                highlightcolor=COLORS["primary"],
                anchor="w",
                justify="left",
                wraplength=510,
                padx=16,
                pady=12,
                cursor="hand2",
                takefocus=True,
            )
            button.pack(fill="x", pady=4)
            button.bind("<Enter>", lambda _e, b=button: self._hover(b, True))
            button.bind("<Leave>", lambda _e, b=button: self._hover(b, False))
            self.option_buttons.append(button)

        self.known_btn = tk.Button(
            options_frame,
            text="我熟悉这个词 · 直接标为熟词（不再常规复习）",
            command=self._mark_known,
            font=font(9, "bold"),
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_text"],
            activebackground="#D2E7DF",
            activeforeground=COLORS["primary_text"],
            disabledforeground=COLORS["muted"],
            relief="flat",
            overrelief="flat",
            bd=0,
            highlightthickness=0,
            padx=12,
            pady=7,
            cursor="hand2",
            takefocus=True,
        )
        self.known_btn.pack(fill="x", pady=(4, 0))
        self.known_btn.bind("<Enter>", lambda _e: self._hover_known(True))
        self.known_btn.bind("<Leave>", lambda _e: self._hover_known(False))

        self.footer = tk.Frame(self.shell, bg=COLORS["bg"])
        self.footer.pack(fill="x", padx=26, pady=(8, 18))
        self.hint_label = tk.Label(
            self.footer,
            text="快捷键：1–4 / A–D 作答 · K 标为熟词 · Esc 关闭",
            bg=COLORS["bg"],
            fg=COLORS["faint"],
            font=font(9),
        )
        self.hint_label.pack(side="left")
        self.next_btn = make_button(
            self.footer,
            "下一题 →",
            self._next,
            kind="primary",
            size=10,
            padx=18,
            pady=8,
        )

    def _hover(self, button: tk.Button, entering: bool) -> None:
        if self.answered:
            return
        if entering:
            button.configure(background="#F0F8F4", highlightbackground=COLORS["primary"])
        else:
            button.configure(background=COLORS["card"], highlightbackground=COLORS["line"])

    def _hover_known(self, entering: bool) -> None:
        if self.answered:
            return
        self.known_btn.configure(
            background="#D2E7DF" if entering else COLORS["primary_soft"]
        )

    def _choose(self, index: int) -> None:
        if self.answered or self._closed:
            return
        self.answered = True
        self.selected_index = index
        feedback = self.on_submit(index)
        correct = bool(feedback.get("correct"))
        box = int(feedback.get("box", 0))

        for idx, button in enumerate(self.option_buttons):
            button.configure(state="disabled", cursor="arrow")
            original = self.question.options[idx]
            if idx == self.question.correct_index:
                button.configure(
                    text=f"✓      {original}",
                    bg=COLORS["success_bg"],
                    fg=COLORS["success"],
                    disabledforeground=COLORS["success"],
                    highlightbackground=COLORS["success_line"],
                )
            elif idx == index:
                button.configure(
                    text=f"✕      {original}",
                    bg=COLORS["danger_bg"],
                    fg=COLORS["danger"],
                    disabledforeground=COLORS["danger"],
                    highlightbackground=COLORS["danger_line"],
                )
            else:
                button.configure(
                    bg=COLORS["disabled_bg"],
                    fg=COLORS["faint"],
                    disabledforeground=COLORS["faint"],
                    highlightbackground=COLORS["line_soft"],
                )
        self.known_btn.configure(
            state="disabled",
            bg=COLORS["disabled_bg"],
            fg=COLORS["faint"],
            disabledforeground=COLORS["faint"],
            cursor="arrow",
        )

        lines: List[str] = []
        if self.entry.meaning_zh:
            lines.append(f"中文   {self.entry.meaning_zh}")
        if self.entry.example:
            lines.append(f"例句   {self.entry.example}")
        if not lines:
            lines.append(f"释义   {self.entry.gloss}")
        self._show_feedback(
            title="✓  回答正确" if correct else "再记一下 · 正确答案已标出",
            right_text=f"下次复习：{review_label(box)}",
            tone="success" if correct else "danger",
            lines=lines,
        )

    def _show_feedback(
        self, *, title: str, right_text: str, tone: str, lines: List[str]
    ) -> None:
        if tone == "success":
            panel_bg, panel_line, title_fg = (
                COLORS["success_bg"],
                COLORS["success_line"],
                COLORS["success"],
            )
        elif tone == "danger":
            panel_bg, panel_line, title_fg = (
                COLORS["danger_bg"],
                COLORS["danger_line"],
                COLORS["danger"],
            )
        else:
            panel_bg, panel_line, title_fg = (
                COLORS["primary_soft"],
                "#BFD7CE",
                COLORS["primary_text"],
            )
        panel = tk.Frame(
            self.shell,
            bg=panel_bg,
            highlightbackground=panel_line,
            highlightthickness=1,
            bd=0,
        )
        panel.pack(fill="x", padx=26, pady=(10, 0), before=self.footer)
        inner = tk.Frame(panel, bg=panel_bg)
        inner.pack(fill="x", padx=14, pady=10)

        top = tk.Frame(inner, bg=panel_bg)
        top.pack(fill="x")
        tk.Label(
            top,
            text=title,
            bg=panel_bg,
            fg=title_fg,
            font=font(10, "bold"),
        ).pack(side="left")
        tk.Label(
            top,
            text=right_text,
            bg=panel_bg,
            fg=COLORS["muted"],
            font=font(9),
        ).pack(side="right")

        tk.Label(
            inner,
            text="\n".join(lines),
            bg=panel_bg,
            fg=COLORS["ink"],
            font=font(9),
            justify="left",
            anchor="w",
            wraplength=526,
        ).pack(fill="x", pady=(6, 0))

        self.hint_label.configure(text="已记录 · 按 Enter 继续")
        self.next_btn.configure(
            text="查看本组结果 →" if self.index == self.total - 1 else "下一题 →"
        )
        self.next_btn.pack(side="right")
        self._relayout()
        try:
            self.next_btn.focus_set()
        except tk.TclError:
            pass

    def _mark_known(self) -> None:
        if self.answered or self._closed:
            return
        feedback = self.on_mark_known()
        self.answered = True
        self.marked_known = True
        self.selected_index = None
        for button in self.option_buttons:
            button.configure(
                state="disabled",
                cursor="arrow",
                bg=COLORS["disabled_bg"],
                fg=COLORS["faint"],
                disabledforeground=COLORS["faint"],
                highlightbackground=COLORS["line_soft"],
            )
        self.known_btn.configure(
            state="disabled",
            text="✓  已标为熟词",
            bg=COLORS["primary_soft"],
            fg=COLORS["muted"],
            disabledforeground=COLORS["muted"],
            cursor="arrow",
        )
        lines: List[str] = [
            "之后不会出现在定时弹窗里；可在 设置 → 记忆曲线 中移回学习。"
        ]
        if self.entry.meaning_zh:
            lines.append(f"中文   {self.entry.meaning_zh}")
        if self.entry.example:
            lines.append(f"例句   {self.entry.example}")
        self._show_feedback(
            title="✓  已标为熟词",
            right_text="已移出常规复习",
            tone="primary",
            lines=lines,
        )

    def _next(self) -> None:
        if self.answered and not self._closed:
            self.on_next()

    def _on_key(self, event) -> None:
        key = str(event.keysym)
        if key == "Escape":
            self.close()
            return
        if self.answered:
            if key in ("Return", "KP_Enter", "space", "Right"):
                self._next()
            return
        lowered = key.lower()
        if lowered in ("1", "a"):
            self._choose(0)
        elif lowered in ("2", "b"):
            self._choose(1)
        elif lowered in ("3", "c"):
            self._choose(2)
        elif lowered in ("4", "d"):
            self._choose(3)
        elif lowered == "k":
            self._mark_known()


class SummaryPopup(_PopupBase):
    width = 520

    def __init__(
        self,
        root: tk.Misc,
        settings: Settings,
        correct: int,
        total: int,
        on_done: Callable[[], None],
        on_again: Callable[[], None],
        known: int = 0,
    ) -> None:
        super().__init__(root, settings)
        self.correct = correct
        self.total = total
        self.known = int(known)
        self.graded = max(0, self.total - self.known)
        self.on_done = on_done
        self.on_again = on_again
        self._build()
        self.win.bind("<Key>", self._on_key)
        self._present()

    def _build(self) -> None:
        self._make_header("本组小结")
        body = tk.Frame(self.shell, bg=COLORS["bg"])
        body.pack(fill="both", expand=True, padx=34, pady=(8, 8))
        accuracy = (self.correct / self.graded) if self.graded else 1.0
        percent = int(round(accuracy * 100))

        tk.Label(
            body,
            text="SESSION COMPLETE",
            bg=COLORS["bg"],
            fg=COLORS["accent"],
            font=en_font(9, "bold"),
        ).pack(anchor="w")
        tk.Label(
            body,
            text="这一组完成啦",
            bg=COLORS["bg"],
            fg=COLORS["ink"],
            font=font(22, "bold"),
        ).pack(anchor="w", pady=(4, 14))
        score_row = tk.Frame(body, bg=COLORS["bg"])
        score_row.pack(fill="x")
        if self.graded:
            tk.Label(
                score_row,
                text=f"{self.correct}",
                bg=COLORS["bg"],
                fg=COLORS["primary"],
                font=en_font(40, "bold"),
            ).pack(side="left")
            tk.Label(
                score_row,
                text=f" / {self.graded}",
                bg=COLORS["bg"],
                fg=COLORS["faint"],
                font=en_font(20),
            ).pack(side="left", anchor="s", pady=(0, 10))
            badge_text = f"正确率 {percent}%"
        else:
            tk.Label(
                score_row,
                text="全组熟词",
                bg=COLORS["bg"],
                fg=COLORS["primary"],
                font=font(27, "bold"),
            ).pack(side="left", pady=(4, 2))
            badge_text = "已收入熟词本"
        tk.Label(
            score_row,
            text=badge_text,
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_text"],
            font=font(10, "bold"),
            padx=12,
            pady=5,
        ).pack(side="right", pady=8)

        bar = tk.Canvas(body, height=8, bg=COLORS["line_soft"], highlightthickness=0, bd=0)
        bar.pack(fill="x", pady=(6, 15))
        bar_width = 440
        bar.create_rectangle(0, 0, bar_width, 8, fill=COLORS["line_soft"], outline="")
        if percent > 0:
            bar.create_rectangle(
                0, 0, max(8, int(bar_width * accuracy)), 8, fill=COLORS["primary"], outline=""
            )

        if not self.graded:
            message = "这一组的词你都熟悉，已全部收入熟词本，不再安排常规复习。"
        elif percent >= 85:
            message = "很稳。这个词已经更靠近长期记忆了。"
        elif percent >= 60:
            message = "不错，答对的词会隔更久再见；错词稍后回来。"
        else:
            message = "别急，混个脸熟也是进步。错词会优先再练。"
        tk.Label(
            body,
            text=message,
            bg=COLORS["bg"],
            fg=COLORS["ink"],
            font=font(10),
            wraplength=440,
            justify="left",
            anchor="w",
        ).pack(fill="x")
        wrong = self.graded - self.correct
        if not self.graded:
            note = "之后可在 设置 → 记忆曲线 中把这些词移回学习。"
        elif self.known > 0:
            note = f"{self.known} 个词已标为熟词并移出常规复习。"
        elif wrong == 0:
            note = "下一轮会按计划时间提醒你。"
        else:
            note = f"{wrong} 个错词会自动回到 10 分钟后的复习队列。"
        tk.Label(
            body,
            text=note,
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=font(9),
            wraplength=440,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(5, 16))

        buttons = tk.Frame(body, bg=COLORS["bg"])
        buttons.pack(fill="x")
        make_button(
            buttons,
            "再来一组",
            self._again,
            kind="primary",
            size=10,
            padx=20,
            pady=10,
        ).pack(side="right")
        make_button(
            buttons,
            "先休息一下",
            self._done,
            kind="secondary",
            size=10,
            padx=18,
            pady=9,
        ).pack(side="right", padx=(0, 10))
        tk.Label(
            body,
            text="Enter 继续按计划提醒 · R 再来一组",
            bg=COLORS["bg"],
            fg=COLORS["faint"],
            font=font(9),
        ).pack(anchor="w", pady=(12, 0))

    def _finish(self, action: str) -> None:
        if self._closed:
            return
        self.destroy()
        if action == "again":
            self.on_again()
        else:
            self.on_done()

    def _done(self) -> None:
        self._finish("done")

    def _again(self) -> None:
        self._finish("again")

    def _on_key(self, event) -> None:
        key = str(event.keysym).lower()
        if key in ("return", "kp_enter", "escape"):
            self._done()
        elif key == "r":
            self._again()
