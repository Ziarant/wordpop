"""Tabbed settings window: sources, levels, scheduling and learning stats."""

from __future__ import annotations

import copy
import os
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from ..config import Settings
from ..models import TARGET_LEVELS, WordEntry, WordPack
from ..packs import (
    PackValidationError,
    pack_ref,
    read_custom_pack,
)
from ..quiz import build_pool
from ..storage import Storage
from .theme import (
    COLORS,
    en_font,
    font,
    make_button,
    make_card,
    make_checkbutton,
    make_radiobutton,
    set_app_icon,
    setup_styles,
)


LEVEL_NAMES = {
    "A2": "入门",
    "B1": "进阶",
    "B2": "中高",
    "C1": "高阶",
    "C2": "精通",
}
PRESETS = (
    ("基础", ("A2", "B1")),
    ("均衡", ("B1", "B2")),
    ("挑战", ("B2", "C1")),
    ("全部", TARGET_LEVELS),
)
WINDOW_WIDTH = 960
WINDOW_HEIGHT = 684
SaveCallback = Callable[[Settings, Dict[str, WordPack], List[str]], Tuple[bool, str]]


class SettingsWindow:
    def __init__(
        self,
        root: tk.Misc,
        settings: Settings,
        all_packs: Sequence[WordPack],
        storage: Storage,
        pool_entries: Sequence[WordEntry],
        on_save: SaveCallback,
        on_close: Optional[Callable[[], None]] = None,
    ) -> None:
        self.root = root
        self.storage = storage
        self.pool_entries = list(pool_entries)
        self.on_save = on_save
        self.on_close = on_close
        self.draft = Settings.from_dict(copy.deepcopy(settings.to_dict()))
        self.available_packs: Dict[str, WordPack] = {pack.id: pack for pack in all_packs}
        self.pending_packs: Dict[str, WordPack] = {}
        self.removed_files: List[str] = []
        self._destroyed = False
        self._pointer_inside_pack_list = False

        self.win = tk.Toplevel(root)
        self.win.title("WordPop · 设置")
        self.win.configure(bg=COLORS["bg"])
        self.win.minsize(900, 640)
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        self.win.bind("<Escape>", lambda _e: self.cancel())
        self.win.bind("<Control-s>", lambda _e: self._save())
        set_app_icon(self.win)
        setup_styles(self.win)

        self.session_var = tk.StringVar(value=str(self.draft.session_size))
        self.interval_var = tk.StringVar(value=str(self.draft.interval_minutes))
        self.snooze_var = tk.StringVar(value=str(self.draft.snooze_minutes))
        self.position_var = tk.StringVar(value=self.draft.popup_position)
        self.reminders_var = tk.BooleanVar(value=self.draft.reminders_enabled)
        self.topmost_var = tk.BooleanVar(value=self.draft.always_on_top)
        self.sound_var = tk.BooleanVar(value=self.draft.sound_enabled)
        self.autostart_var = tk.BooleanVar(value=self.draft.launch_at_login)
        self.level_vars: Dict[str, tk.BooleanVar] = {
            level: tk.BooleanVar(value=level in self.draft.levels) for level in TARGET_LEVELS
        }
        self.pack_vars: Dict[str, tk.BooleanVar] = {}
        self.stats: Dict[str, object] = {}

        self._build()
        self._render_pack_rows()
        self._refresh_pool_count()
        self._refresh_stats()
        self._place()
        self.win.after(100, self._focus)

    # -- window scaffolding -------------------------------------------------

    def _place(self) -> None:
        left, top, right, bottom = 0, 0, self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        try:
            import ctypes

            class _Rect(ctypes.Structure):
                _fields_ = [
                    ("left", ctypes.c_long),
                    ("top", ctypes.c_long),
                    ("right", ctypes.c_long),
                    ("bottom", ctypes.c_long),
                ]

            rect = _Rect()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
        except Exception:
            pass
        width = min(WINDOW_WIDTH, max(880, right - left - 40))
        height = min(WINDOW_HEIGHT, max(640, bottom - top - 52))
        x = left + max(0, (right - left - width) // 2)
        y = top + max(0, (bottom - top - height) // 2)
        self.win.geometry(f"{width}x{height}+{x}+{y}")

    def _focus(self) -> None:
        if self._destroyed:
            return
        try:
            self.win.deiconify()
            self.win.lift()
            self.win.focus_force()
        except tk.TclError:
            pass

    def _build(self) -> None:
        header = tk.Frame(self.win, bg=COLORS["bg"])
        header.pack(fill="x", padx=30, pady=(12, 2))
        text_box = tk.Frame(header, bg=COLORS["bg"])
        text_box.pack(side="left")
        tk.Label(
            text_box,
            text="设置",
            bg=COLORS["bg"],
            fg=COLORS["ink"],
            font=font(21, "bold"),
        ).pack(anchor="w")
        tk.Label(
            text_box,
            text="让每一次弹窗，都刚好适合现在的你。",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=font(9),
        ).pack(anchor="w", pady=(1, 0))
        tk.Label(
            header,
            text="WORD POP  /  后台设置",
            bg=COLORS["bg"],
            fg=COLORS["faint"],
            font=en_font(9, "bold"),
        ).pack(side="right", anchor="n", pady=(8, 0))

        setup_styles(self.win)
        self.notebook = ttk.Notebook(self.win, style="WordPop.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=24, pady=(0, 2))
        self.tab_packs = tk.Frame(self.notebook, bg=COLORS["bg"])
        self.tab_schedule = tk.Frame(self.notebook, bg=COLORS["bg"])
        self.tab_stats = tk.Frame(self.notebook, bg=COLORS["bg"])
        self.notebook.add(self.tab_packs, text="词库与难度")
        self.notebook.add(self.tab_schedule, text="弹窗节奏")
        self.notebook.add(self.tab_stats, text="学习数据")

        self._build_packs_tab()
        self._build_schedule_tab()
        self._build_stats_tab()

        footer = tk.Frame(self.win, bg=COLORS["bg"])
        footer.pack(fill="x", padx=30, pady=(0, 12))
        make_button(
            footer,
            "保存设置",
            self._save,
            kind="primary",
            size=10,
            padx=22,
            pady=9,
        ).pack(side="right")
        make_button(
            footer,
            "取消",
            self.cancel,
            kind="secondary",
            size=10,
            padx=18,
            pady=8,
        ).pack(side="right", padx=(0, 10))
        self.status_label = tk.Label(
            footer,
            text="更改会在点击“保存设置”后生效。",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=font(9),
            anchor="w",
        )
        self.status_label.pack(side="left", fill="x", expand=True)

    # -- tab 1: packs and difficulty ---------------------------------------

    def _build_packs_tab(self) -> None:
        tab = self.tab_packs
        rule = tk.Frame(
            tab,
            bg=COLORS["primary_soft"],
            highlightbackground="#C7DDD5",
            highlightthickness=1,
            bd=0,
        )
        rule.pack(fill="x", padx=4, pady=(6, 0))
        rule_inner = tk.Frame(rule, bg=COLORS["primary_soft"])
        rule_inner.pack(fill="x", padx=16, pady=(9, 10))
        tk.Label(
            rule_inner,
            text="出题规则",
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_text"],
            font=font(9, "bold"),
        ).pack(anchor="w")
        tk.Label(
            rule_inner,
            text="四选一：正确项是目标词的英文释义；三个干扰项来自同词性、不同主题的其他单词。所有选项用词都比目标词至少低一个 CEFR 级别。",
            bg=COLORS["primary_soft"],
            fg=COLORS["ink"],
            font=font(9),
            justify="left",
            anchor="w",
            wraplength=820,
        ).pack(fill="x", pady=(2, 0))

        diff_outer, diff = make_card(tab)
        diff_outer.pack(fill="x", padx=4, pady=(8, 0))
        top = tk.Frame(diff, bg=COLORS["card"])
        top.pack(fill="x")
        tk.Label(
            top,
            text="目标难度",
            bg=COLORS["card"],
            fg=COLORS["ink"],
            font=font(10, "bold"),
        ).pack(side="left")
        tk.Label(
            top,
            text="选择要练的单词等级（CEFR）",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=font(9),
        ).pack(side="left", padx=(10, 0))
        self.pool_count_label = tk.Label(
            top,
            text="当前出题池：0 词",
            bg=COLORS["card"],
            fg=COLORS["primary_text"],
            font=font(9, "bold"),
        )
        self.pool_count_label.pack(side="right")

        levels_row = tk.Frame(diff, bg=COLORS["card"])
        levels_row.pack(fill="x", pady=(5, 0))
        for level in TARGET_LEVELS:
            make_checkbutton(
                levels_row,
                f"{level}  {LEVEL_NAMES[level]}",
                self.level_vars[level],
                command=self._levels_changed,
                bg=COLORS["card"],
                size=10,
            ).pack(side="left", padx=(0, 16))
        preset_row = tk.Frame(diff, bg=COLORS["card"])
        preset_row.pack(fill="x", pady=(3, 0))
        tk.Label(
            preset_row,
            text="快速选择",
            bg=COLORS["card"],
            fg=COLORS["faint"],
            font=font(9),
        ).pack(side="left", padx=(0, 2))
        for label, levels in PRESETS:
            make_button(
                preset_row,
                label,
                lambda chosen=levels: self._apply_preset(chosen),
                kind="ghost",
                size=9,
                padx=9,
                pady=3,
                bg=COLORS["card"],
            ).pack(side="left", padx=(2, 0))

        packs_outer, packs_body = make_card(tab, pad=14)
        packs_outer.pack(fill="both", expand=True, padx=4, pady=(8, 2))
        packs_head = tk.Frame(packs_body, bg=COLORS["card"])
        packs_head.pack(fill="x")
        tk.Label(
            packs_head,
            text="单词来源",
            bg=COLORS["card"],
            fg=COLORS["ink"],
            font=font(10, "bold"),
        ).pack(side="left")
        tk.Label(
            packs_head,
            text="勾选启用的词库；自定义词库可随时移除。",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=font(9),
        ).pack(side="left", padx=(10, 0))
        make_button(
            packs_head,
            "＋ 导入 JSON / CSV",
            self._import_pack,
            kind="soft",
            size=9,
            padx=12,
            pady=5,
        ).pack(side="right")

        list_holder = tk.Frame(packs_body, bg=COLORS["card"])
        list_holder.pack(fill="both", expand=True, pady=(8, 0))
        self.pack_canvas = tk.Canvas(
            list_holder,
            bg=COLORS["card"],
            highlightthickness=0,
            bd=0,
            height=194,
            yscrollincrement=18,
        )
        scrollbar = ttk.Scrollbar(
            list_holder,
            orient="vertical",
            command=self.pack_canvas.yview,
            style="WordPop.Vertical.TScrollbar",
        )
        self.pack_canvas.configure(yscrollcommand=scrollbar.set)
        self.pack_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y", padx=(6, 0))
        self.pack_inner = tk.Frame(self.pack_canvas, bg=COLORS["card"])
        self._pack_window_id = self.pack_canvas.create_window(
            (0, 0), window=self.pack_inner, anchor="nw"
        )
        self.pack_inner.bind("<Configure>", self._on_pack_inner_configure)
        self.pack_canvas.bind("<Configure>", self._on_pack_canvas_configure)
        self.pack_canvas.bind("<Enter>", lambda _e: self._set_pointer_in_pack_list(True))
        self.pack_canvas.bind("<Leave>", lambda _e: self._set_pointer_in_pack_list(False))
        self.pack_inner.bind("<Enter>", lambda _e: self._set_pointer_in_pack_list(True))
        self.pack_inner.bind("<Leave>", lambda _e: self._set_pointer_in_pack_list(False))
        self.win.bind_all("<MouseWheel>", self._on_mousewheel)

    def _set_pointer_in_pack_list(self, inside: bool) -> None:
        self._pointer_inside_pack_list = inside

    def _on_mousewheel(self, event) -> None:
        if not self._pointer_inside_pack_list or self._destroyed:
            return
        try:
            if not self.pack_canvas.winfo_exists():
                return
            steps = int(-event.delta / 120) if event.delta else 0
            if steps:
                self.pack_canvas.yview_scroll(steps, "units")
        except tk.TclError:
            pass

    def _on_pack_inner_configure(self, _event=None) -> None:
        try:
            self.pack_canvas.configure(scrollregion=self.pack_canvas.bbox("all"))
        except tk.TclError:
            pass

    def _on_pack_canvas_configure(self, event) -> None:
        try:
            self.pack_canvas.itemconfigure(self._pack_window_id, width=event.width)
        except tk.TclError:
            pass

    def _render_pack_rows(self) -> None:
        for child in self.pack_inner.winfo_children():
            child.destroy()
        self.pack_vars = {}
        ordered = [pack for pack in self.available_packs.values()]
        for index, pack in enumerate(ordered):
            row = tk.Frame(self.pack_inner, bg=COLORS["card"])
            row.pack(fill="x", pady=(0, 8))
            enabled = pack.id in self.draft.enabled_packs
            var = tk.BooleanVar(value=enabled)
            self.pack_vars[pack.id] = var
            check = make_checkbutton(
                row,
                "",
                var,
                command=lambda pid=pack.id, v=var: self._toggle_pack(pid, v),
                bg=COLORS["card"],
            )
            check.pack(side="left", anchor="n", padx=(0, 4))
            content = tk.Frame(row, bg=COLORS["card"])
            content.pack(side="left", fill="x", expand=True)
            title_row = tk.Frame(content, bg=COLORS["card"])
            title_row.pack(fill="x")
            tk.Label(
                title_row,
                text=pack.name,
                bg=COLORS["card"],
                fg=COLORS["ink"],
                font=font(10, "bold"),
            ).pack(side="left")
            tk.Label(
                title_row,
                text="内置" if pack.builtin else "自定义",
                bg=COLORS["primary_soft"] if pack.builtin else COLORS["accent_soft"],
                fg=COLORS["primary_text"] if pack.builtin else "#8A5B1F",
                font=font(8, "bold"),
                padx=7,
                pady=1,
            ).pack(side="left", padx=(8, 0))
            tk.Label(
                title_row,
                text=pack.id,
                bg=COLORS["card"],
                fg=COLORS["faint"],
                font=en_font(8),
            ).pack(side="left", padx=(8, 0))
            level_text = "  ·  ".join(
                f"{level} × {count}" for level, count in pack.level_counts().items()
            )
            tk.Label(
                title_row,
                text=level_text,
                bg=COLORS["card"],
                fg=COLORS["muted"],
                font=en_font(8),
            ).pack(side="right")
            if not pack.builtin:
                make_button(
                    title_row,
                    "移除",
                    lambda pid=pack.id: self._remove_pack(pid),
                    kind="danger",
                    size=8,
                    padx=8,
                    pady=2,
                ).pack(side="right", padx=(0, 8))
            tk.Label(
                content,
                text=pack.description or "导入的自定义词库",
                bg=COLORS["card"],
                fg=COLORS["muted"],
                font=font(9),
                justify="left",
                anchor="w",
                wraplength=720,
            ).pack(fill="x", pady=(2, 0))
            if index < len(ordered) - 1:
                tk.Frame(self.pack_inner, bg=COLORS["line_soft"], height=1).pack(
                    fill="x", pady=(0, 8)
                )
        self.pack_inner.update_idletasks()
        self.pack_canvas.configure(scrollregion=self.pack_canvas.bbox("all"))

    def _toggle_pack(self, pack_id: str, var: tk.BooleanVar) -> None:
        enabled = set(self.draft.enabled_packs)
        if var.get():
            enabled.add(pack_id)
        else:
            enabled.discard(pack_id)
        self.draft.enabled_packs = [
            pid for pid in self.available_packs if pid in enabled
        ]
        self._refresh_pool_count()

    def _levels_changed(self) -> None:
        self.draft.levels = [
            level for level in TARGET_LEVELS if self.level_vars[level].get()
        ]
        self._refresh_pool_count()

    def _apply_preset(self, levels: Sequence[str]) -> None:
        for level, var in self.level_vars.items():
            var.set(level in levels)
        self._levels_changed()

    def _active_packs(self) -> List[WordPack]:
        return [
            self.available_packs[pack_id]
            for pack_id in self.draft.enabled_packs
            if pack_id in self.available_packs
        ]

    def _refresh_pool_count(self) -> None:
        pool = build_pool(self._active_packs(), self.draft.levels)
        self.pool_count_label.configure(
            text=f"当前出题池：{len(pool)} 词",
            fg=COLORS["primary_text"] if pool else COLORS["danger"],
        )

    def _import_pack(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.win,
            title="导入 WordPop 词库",
            filetypes=[
                ("WordPop 词库", "*.json *.csv"),
                ("JSON 词库", "*.json"),
                ("CSV 词库", "*.csv"),
            ],
        )
        if not path:
            return
        try:
            pack = read_custom_pack(Path(path))
        except PackValidationError as exc:
            messagebox.showerror("导入失败", str(exc), parent=self.win)
            return
        if pack.id in self.available_packs:
            if pack.id not in self.draft.enabled_packs:
                self.draft.enabled_packs.append(pack.id)
            self._render_pack_rows()
            self._refresh_pool_count()
            self._set_status("这个词库已经导入过了，已为你勾选启用。")
            return
        self.available_packs[pack.id] = pack
        self.pending_packs[pack.id] = pack
        # Re-importing a pack that was removed earlier in this same draft must
        # cancel the pending deletion; otherwise Save would write the file and
        # then immediately delete it again.
        self.removed_files = [
            name for name in self.removed_files if name != f"{pack.id}.json"
        ]
        self.draft.custom_packs.append(pack_ref(pack))
        if pack.id not in self.draft.enabled_packs:
            self.draft.enabled_packs.append(pack.id)
        self._render_pack_rows()
        self._refresh_pool_count()
        self._set_status(f"已加入草稿：{pack.name}（{len(pack.words)} 词）。保存后生效。")

    def _remove_pack(self, pack_id: str) -> None:
        pack = self.available_packs.get(pack_id)
        if pack is None or pack.builtin:
            return
        if not messagebox.askyesno(
            "移除词库",
            f"确定要移除自定义词库 “{pack.name}” 吗？\n词库文件会在保存设置后删除。",
            parent=self.win,
        ):
            return
        if pack_id in self.pending_packs:
            self.pending_packs.pop(pack_id, None)
        else:
            for ref in self.draft.custom_packs:
                if ref.get("id") == pack_id:
                    self.removed_files.append(str(ref.get("file", "")))
        self.draft.custom_packs = [
            ref for ref in self.draft.custom_packs if ref.get("id") != pack_id
        ]
        self.draft.enabled_packs = [
            item for item in self.draft.enabled_packs if item != pack_id
        ]
        self.available_packs.pop(pack_id, None)
        self._render_pack_rows()
        self._refresh_pool_count()
        self._set_status(f"已移除 {pack.name}，保存后生效。")

    # -- tab 2: scheduling and habits --------------------------------------

    def _build_schedule_tab(self) -> None:
        tab = self.tab_schedule
        outer, body = make_card(tab, pad=14)
        outer.pack(fill="x", padx=4, pady=(6, 0))
        tk.Label(
            body,
            text="提醒计划",
            bg=COLORS["card"],
            fg=COLORS["ink"],
            font=font(10, "bold"),
        ).pack(anchor="w", pady=(0, 2))

        self._make_spin_row(
            body,
            "每轮题目数量",
            "一组 3–12 题；答完后弹出小结。",
            self.session_var,
            3,
            12,
            "题",
        )
        self._make_spin_row(
            body,
            "两次提醒的间隔",
            "一轮结束后，隔多久弹出下一组；从托盘手动开始不受影响。",
            self.interval_var,
            1,
            240,
            "分钟",
        )
        self._make_spin_row(
            body,
            "提前关闭后的稍后提醒",
            "没答完就关掉弹窗，隔多久再出现。",
            self.snooze_var,
            1,
            120,
            "分钟",
        )

        position_row = tk.Frame(body, bg=COLORS["card"])
        position_row.pack(fill="x", pady=(7, 0))
        tk.Label(
            position_row,
            text="弹窗出现的位置",
            bg=COLORS["card"],
            fg=COLORS["ink"],
            font=font(10, "bold"),
        ).pack(side="left")
        tk.Label(
            position_row,
            text="默认贴近桌面右下角，也可以固定在屏幕中央。",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=font(9),
        ).pack(side="left", padx=(10, 0))
        pos_controls = tk.Frame(position_row, bg=COLORS["card"])
        pos_controls.pack(side="right")
        make_radiobutton(
            pos_controls, "右下角", self.position_var, "bottom_right", bg=COLORS["card"]
        ).pack(side="left", padx=(0, 10))
        make_radiobutton(
            pos_controls, "屏幕中央", self.position_var, "center", bg=COLORS["card"]
        ).pack(side="left")

        habits_outer, habits = make_card(tab, pad=14)
        habits_outer.pack(fill="x", padx=4, pady=(8, 0))
        tk.Label(
            habits,
            text="使用习惯",
            bg=COLORS["card"],
            fg=COLORS["ink"],
            font=font(10, "bold"),
        ).pack(anchor="w", pady=(0, 2))
        self._make_check_row(
            habits,
            "启用定时提醒",
            "关闭后不再自动弹出，但仍可从托盘图标选择“立即背一组”。",
            self.reminders_var,
        )
        self._make_check_row(
            habits,
            "弹窗始终显示在最前面",
            "避免弹窗被当前的全屏窗口挡住。",
            self.topmost_var,
        )
        self._make_check_row(
            habits,
            "显示答案时播放提示音",
            "使用 Windows 自带提示音，不下载额外音效。",
            self.sound_var,
        )
        self._make_check_row(
            habits,
            "登录 Windows 后自动启动 WordPop",
            "只写入当前用户的启动项，不需要管理员权限。",
            self.autostart_var,
        )
        tk.Label(
            tab,
            text="关闭设置窗口不会退出程序；WordPop 会留在系统托盘继续计时，右键托盘图标可以暂停提醒或退出。",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=font(9),
            justify="left",
            anchor="w",
            wraplength=820,
        ).pack(fill="x", padx=8, pady=(8, 0))

    def _make_spin_row(
        self,
        parent: tk.Misc,
        title: str,
        description: str,
        variable: tk.StringVar,
        minimum: int,
        maximum: int,
        unit: str,
    ) -> None:
        row = tk.Frame(parent, bg=COLORS["card"])
        row.pack(fill="x", pady=6)
        tk.Label(
            row,
            text=title,
            bg=COLORS["card"],
            fg=COLORS["ink"],
            font=font(10, "bold"),
        ).pack(side="left")
        tk.Label(
            row,
            text=description,
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=font(9),
        ).pack(side="left", padx=(10, 0))
        control = tk.Frame(row, bg=COLORS["card"])
        control.pack(side="right", padx=(14, 0))
        spin = tk.Spinbox(
            control,
            from_=minimum,
            to=maximum,
            textvariable=variable,
            width=6,
            font=en_font(11),
            justify="center",
            bg=COLORS["card_soft"],
            fg=COLORS["ink"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=COLORS["line"],
            highlightcolor=COLORS["primary"],
            buttonbackground=COLORS["bg_alt"],
            insertwidth=1,
            repeatdelay=300,
            repeatinterval=60,
        )
        spin.pack(side="left", ipady=4)
        tk.Label(
            control,
            text=unit,
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=font(9),
        ).pack(side="left", padx=(6, 0))

    def _make_check_row(
        self, parent: tk.Misc, title: str, description: str, variable: tk.BooleanVar
    ) -> None:
        row = tk.Frame(parent, bg=COLORS["card"])
        row.pack(fill="x", pady=5)
        make_checkbutton(row, "", variable, bg=COLORS["card"]).pack(
            side="left", anchor="n", padx=(0, 4)
        )
        tk.Label(
            row,
            text=title,
            bg=COLORS["card"],
            fg=COLORS["ink"],
            font=font(10, "bold"),
        ).pack(side="left")
        tk.Label(
            row,
            text=description,
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=font(9),
        ).pack(side="left", padx=(8, 0))

    # -- tab 3: learning statistics ----------------------------------------

    def _build_stats_tab(self) -> None:
        tab = self.tab_stats
        cards_row = tk.Frame(tab, bg=COLORS["bg"])
        cards_row.pack(fill="x", padx=0, pady=(6, 0))
        for index in range(4):
            cards_row.grid_columnconfigure(index, weight=1, uniform="stats")
        self.stat_values: Dict[str, tk.Label] = {}
        self.stat_captions: Dict[str, tk.Label] = {}
        definitions = (
            ("attempts", "累计作答", "/ 次"),
            ("accuracy", "总正确率", ""),
            ("mastered", "已掌握", "/ 词"),
            ("due_now", "当前待复习", "/ 词"),
        )
        for index, (key, title, _suffix) in enumerate(definitions):
            outer, body = make_card(cards_row, pad=11)
            outer.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 5, 0 if index == 3 else 5))
            tk.Label(
                body,
                text=title,
                bg=COLORS["card"],
                fg=COLORS["muted"],
                font=font(9),
            ).pack(anchor="w")
            value = tk.Label(
                body,
                text="0",
                bg=COLORS["card"],
                fg=COLORS["ink"],
                font=en_font(21, "bold"),
            )
            value.pack(anchor="w", pady=(1, 0))
            self.stat_values[key] = value
            caption = tk.Label(
                body,
                text="",
                bg=COLORS["card"],
                fg=COLORS["faint"],
                font=font(8),
            )
            caption.pack(anchor="w")
            self.stat_captions[key] = caption

        chart_outer, chart_body = make_card(tab, pad=14)
        chart_outer.pack(fill="both", expand=True, padx=0, pady=(8, 0))
        chart_header = tk.Frame(chart_body, bg=COLORS["card"])
        chart_header.pack(fill="x")
        tk.Label(
            chart_header,
            text="各难度正确率",
            bg=COLORS["card"],
            fg=COLORS["ink"],
            font=font(10, "bold"),
        ).pack(side="left")
        tk.Label(
            chart_header,
            text="按当前出题池内的目标词等级统计",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=font(9),
        ).pack(side="left", padx=(10, 0))
        self.chart_canvas = tk.Canvas(
            chart_body,
            height=142,
            bg=COLORS["card"],
            highlightthickness=0,
            bd=0,
        )
        self.chart_canvas.pack(fill="both", expand=True, pady=(6, 0))
        self.chart_canvas.bind("<Configure>", lambda _e: self._draw_chart())
        tk.Label(
            chart_body,
            text="掌握规则：连续答对会依次进入 1 天、3 天、7 天、14 天复习间隔；答错回到最短间隔，约 10 分钟后优先重练。",
            bg=COLORS["card"],
            fg=COLORS["faint"],
            font=font(8),
            justify="left",
            anchor="w",
            wraplength=840,
        ).pack(fill="x", pady=(4, 0))

        data_outer, data_body = make_card(tab, pad=12)
        data_outer.pack(fill="x", padx=0, pady=(8, 0))
        data_text = tk.Frame(data_body, bg=COLORS["card"])
        data_text.pack(side="left", fill="x", expand=True)
        tk.Label(
            data_text,
            text="本地学习数据",
            bg=COLORS["card"],
            fg=COLORS["ink"],
            font=font(9, "bold"),
        ).pack(anchor="w")
        # Show a portable, privacy-friendly location instead of embedding a
        # real Windows user name in screenshots or on-screen hints.
        data_path = Path(self.storage.path.parent)
        data_dir = "WordPop 本地数据目录"
        if os.name == "nt":
            appdata = os.environ.get("APPDATA")
            if appdata:
                try:
                    relative = data_path.resolve().relative_to(Path(appdata).resolve())
                    data_dir = "%APPDATA%\\" + str(relative)
                except (ValueError, OSError):
                    data_dir = "WORDPOP_HOME 指定的数据目录"
        else:
            data_dir = "~/.config/wordpop（或 WORDPOP_HOME）"
        tk.Label(
            data_text,
            text=data_dir,
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=en_font(8),
            anchor="w",
        ).pack(anchor="w")
        buttons = tk.Frame(data_body, bg=COLORS["card"])
        buttons.pack(side="right")
        make_button(
            buttons,
            "打开数据目录",
            self._open_data_dir,
            kind="secondary",
            size=9,
            padx=12,
            pady=6,
        ).pack(side="left")
        make_button(
            buttons,
            "重置学习进度",
            self._reset_progress,
            kind="danger",
            size=9,
            padx=12,
            pady=6,
        ).pack(side="left", padx=(8, 0))

    def _refresh_stats(self) -> None:
        try:
            self.stats = self.storage.stats(self.pool_entries)
        except Exception:
            self.stats = {}
            return
        attempts = int(self.stats.get("attempts", 0) or 0)
        accuracy = float(self.stats.get("accuracy", 0.0) or 0.0)
        mastered = int(self.stats.get("mastered", 0) or 0)
        due_now = int(self.stats.get("due_now", 0) or 0)
        seen = int(self.stats.get("seen_count", 0) or 0)
        pool_size = int(self.stats.get("pool_size", 0) or 0)
        correct = int(self.stats.get("correct", 0) or 0)
        self.stat_values["attempts"].configure(text=str(attempts))
        self.stat_values["accuracy"].configure(text=f"{round(accuracy * 100)}%")
        self.stat_values["mastered"].configure(text=str(mastered))
        self.stat_values["due_now"].configure(text=str(due_now))
        self.stat_captions["attempts"].configure(text=f"覆盖 {seen} / {pool_size} 词")
        self.stat_captions["accuracy"].configure(text=f"答对 {correct} 次")
        self.stat_captions["mastered"].configure(text="进入 7 天及以上间隔")
        self.stat_captions["due_now"].configure(text="已到期或尚未学习")
        self._draw_chart()

    def _draw_chart(self) -> None:
        canvas = getattr(self, "chart_canvas", None)
        if canvas is None or self._destroyed:
            return
        try:
            canvas.delete("all")
            width = max(int(canvas.winfo_width()), 640)
            height = max(int(canvas.winfo_height()), 142)
        except tk.TclError:
            return
        by_level = self.stats.get("by_level", {}) if self.stats else {}
        levels = list(by_level.items())
        if not levels:
            canvas.create_text(
                width // 2,
                height // 2,
                text="当前没有可统计的难度，先调整词库与难度吧。",
                fill=COLORS["muted"],
                font=font(9),
            )
            return
        left, right, top, bottom = 18, 18, 20, 26
        baseline = height - bottom
        usable = max(20, baseline - top)
        slot = (width - left - right) / len(levels)
        canvas.create_line(left, baseline, width - right, baseline, fill=COLORS["line"])
        for index, (level, bucket) in enumerate(levels):
            attempts = int(bucket.get("attempts", 0))
            accuracy = float(bucket.get("accuracy", 0.0)) if attempts else 0.0
            center = left + slot * (index + 0.5)
            bar_width = min(38, max(20, slot * 0.36))
            x0 = center - bar_width / 2
            x1 = center + bar_width / 2
            canvas.create_rectangle(
                x0, top, x1, baseline, fill=COLORS["line_soft"], outline=""
            )
            if attempts:
                bar_height = max(4, usable * min(accuracy, 1.0))
                fill = COLORS["primary"] if accuracy >= 0.5 else COLORS["accent"]
                canvas.create_rectangle(
                    x0, baseline - bar_height, x1, baseline, fill=fill, outline=""
                )
                canvas.create_text(
                    center,
                    baseline - bar_height - 10,
                    text=f"{round(accuracy * 100)}%",
                    fill=COLORS["ink"],
                    font=en_font(9, "bold"),
                )
            else:
                canvas.create_text(
                    center,
                    baseline - 14,
                    text="—",
                    fill=COLORS["faint"],
                    font=en_font(10),
                )
            canvas.create_text(
                center,
                baseline + 13,
                text=f"{level} · {attempts} 题",
                fill=COLORS["muted"],
                font=font(8),
            )

    def _reset_progress(self) -> None:
        if not messagebox.askyesno(
            "重置学习进度",
            "确定要清空所有答题记录和复习计划吗？\n\n此操作无法撤销；词库、设置和自定义词库文件不受影响。",
            parent=self.win,
            icon="warning",
        ):
            return
        try:
            self.storage.reset_progress()
        except Exception as exc:
            messagebox.showerror("重置失败", str(exc), parent=self.win)
            return
        self._refresh_stats()
        self._set_status("学习进度已清空，可以重新开始了。")

    def _open_data_dir(self) -> None:
        directory = str(self.storage.path.parent)
        try:
            if os.name == "nt":
                os.startfile(directory)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", directory])
        except Exception as exc:
            messagebox.showerror("无法打开目录", f"{directory}\n\n{exc}", parent=self.win)

    # -- save / close -------------------------------------------------------

    def _set_status(self, text: str) -> None:
        try:
            self.status_label.configure(text=text)
        except tk.TclError:
            pass

    def _collect_draft(self) -> Optional[Settings]:
        try:
            session_size = int(self.session_var.get().strip())
            interval_minutes = int(self.interval_var.get().strip())
            snooze_minutes = int(self.snooze_var.get().strip())
        except ValueError:
            messagebox.showerror(
                "输入有误",
                "每轮题数、提醒间隔和稍后提醒都必须是整数。",
                parent=self.win,
            )
            return None
        self.draft.levels = [
            level for level in TARGET_LEVELS if self.level_vars[level].get()
        ]
        self.draft.session_size = session_size
        self.draft.interval_minutes = interval_minutes
        self.draft.snooze_minutes = snooze_minutes
        self.draft.popup_position = self.position_var.get()
        self.draft.reminders_enabled = bool(self.reminders_var.get())
        self.draft.always_on_top = bool(self.topmost_var.get())
        self.draft.sound_enabled = bool(self.sound_var.get())
        self.draft.launch_at_login = bool(self.autostart_var.get())
        self.draft.enabled_packs = [
            pack_id
            for pack_id in self.draft.enabled_packs
            if pack_id in self.available_packs
        ]
        self.draft.custom_packs = [
            ref
            for ref in self.draft.custom_packs
            if ref.get("id") in self.available_packs
            and not self.available_packs[ref["id"]].builtin
        ]
        errors = self.draft.validate()
        if errors:
            messagebox.showerror("无法保存", "\n".join(errors), parent=self.win)
            return None
        return self.draft

    def _save(self) -> None:
        draft = self._collect_draft()
        if draft is None:
            return
        try:
            ok, message = self.on_save(
                Settings.from_dict(copy.deepcopy(draft.to_dict())),
                dict(self.pending_packs),
                list(self.removed_files),
            )
        except Exception as exc:
            messagebox.showerror("保存失败", f"保存设置时出错：{exc}", parent=self.win)
            return
        if not ok:
            messagebox.showerror("保存失败", message or "无法写入设置。", parent=self.win)
            return
        if message:
            messagebox.showwarning("设置已保存，但有提示", message, parent=self.win)
        self._destroy()
        if self.on_close:
            self.on_close()

    def cancel(self) -> None:
        if self._destroyed:
            return
        self._destroy()
        if self.on_close:
            self.on_close()

    def _destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        try:
            self.win.unbind_all("<MouseWheel>")
        except tk.TclError:
            pass
        try:
            self.win.destroy()
        except tk.TclError:
            pass
