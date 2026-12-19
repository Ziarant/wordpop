"""Shared visual language and small Tk helpers."""

from __future__ import annotations

import ctypes
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Callable, Optional, Tuple

from ..paths import asset_file


COLORS = {
    "bg": "#F5F1E8",
    "bg_alt": "#EDE8DE",
    "card": "#FFFFFF",
    "card_soft": "#FBF9F5",
    "ink": "#172B2A",
    "muted": "#687671",
    "faint": "#98A29D",
    "line": "#D9D3C7",
    "line_soft": "#ECE7DD",
    "primary": "#0E6B5C",
    "primary_hover": "#0A5548",
    "primary_soft": "#E2F0EB",
    "primary_text": "#0B594B",
    "accent": "#D5963D",
    "accent_soft": "#FAF0DF",
    "success": "#1B7650",
    "success_bg": "#E8F5EE",
    "success_line": "#9FCFB7",
    "danger": "#B24A3B",
    "danger_bg": "#FBECE8",
    "danger_line": "#E0A59A",
    "disabled_bg": "#F1EEE7",
    "white": "#FFFFFF",
}

FONT_UI = "Microsoft YaHei UI"
FONT_EN = "Segoe UI"


def font(size: int, weight: str = "normal", family: Optional[str] = None) -> Tuple[str, int, str]:
    return (family or FONT_UI, int(size), weight)


def en_font(size: int, weight: str = "normal") -> Tuple[str, int, str]:
    return (FONT_EN, int(size), weight)


def setup_styles(root: tk.Misc) -> ttk.Style:
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(
        "WordPop.TNotebook",
        background=COLORS["bg"],
        borderwidth=0,
        tabmargins=(0, 6, 0, 0),
        lightcolor=COLORS["bg"],
        darkcolor=COLORS["bg"],
    )
    style.configure(
        "WordPop.TNotebook.Tab",
        background=COLORS["bg_alt"],
        foreground=COLORS["muted"],
        padding=(22, 8),
        font=font(10),
        borderwidth=0,
        focuscolor=COLORS["bg_alt"],
    )
    style.map(
        "WordPop.TNotebook.Tab",
        background=[("selected", COLORS["card"]), ("active", COLORS["primary_soft"])],
        foreground=[("selected", COLORS["primary_text"]), ("active", COLORS["ink"])],
        font=[("selected", font(10, "bold"))],
        padding=[("selected", (22, 9))],
    )
    style.configure(
        "WordPop.Vertical.TScrollbar",
        background=COLORS["line"],
        troughcolor=COLORS["bg"],
        borderwidth=0,
        arrowsize=12,
        relief="flat",
    )
    style.map("WordPop.Vertical.TScrollbar", background=[("active", COLORS["faint"])])
    return style


def set_app_icon(win: tk.Misc) -> None:
    path = asset_file("wordpop.ico")
    if path.exists():
        try:
            win.iconbitmap(default=str(path))
        except tk.TclError:
            pass


class _Rect(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


def work_area() -> Tuple[int, int, int, int]:
    """Return the usable desktop rectangle (left, top, right, bottom)."""

    import os

    if os.name == "nt":
        try:
            rect = _Rect()
            # SPI_GETWORKAREA = 0x0030
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                return rect.left, rect.top, rect.right, rect.bottom
        except Exception:
            pass
    return 0, 0, 1366, 728


def place_window(
    win: tk.Toplevel,
    width: int,
    height: int,
    position: str = "center",
    margin: int = 24,
) -> Tuple[int, int]:
    left, top, right, bottom = work_area()
    available_w = max(width, right - left)
    available_h = max(height, bottom - top)
    if position == "bottom_right":
        x = right - width - margin
        y = bottom - height - margin
        x = max(left + 8, x)
        y = max(top + 8, y)
    else:
        x = left + max(0, (available_w - width) // 2)
        y = top + max(0, (available_h - height) // 2)
    win.geometry(f"{width}x{height}+{x}+{y}")
    return x, y


def make_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    *,
    kind: str = "primary",
    size: int = 10,
    padx: int = 18,
    pady: int = 9,
    **kwargs,
) -> tk.Button:
    palette = {
        "primary": (COLORS["primary"], COLORS["white"], COLORS["primary_hover"], COLORS["white"]),
        "secondary": (COLORS["card"], COLORS["ink"], COLORS["bg_alt"], COLORS["ink"]),
        "ghost": (COLORS["bg"], COLORS["primary_text"], COLORS["primary_soft"], COLORS["primary_text"]),
        "soft": (COLORS["primary_soft"], COLORS["primary_text"], "#D4E8E0", COLORS["primary_text"]),
        "danger": (COLORS["danger_bg"], COLORS["danger"], "#F6DDD7", COLORS["danger"]),
    }
    bg, fg, hover_bg, hover_fg = palette.get(kind, palette["primary"])
    if "bg" in kwargs:
        # Lets a ghost button sit on a white card without flashing back to the
        # page background after the pointer leaves it.
        bg = kwargs.pop("bg")
    has_border = kind in ("secondary",)
    button = tk.Button(
        parent,
        text=text,
        command=command,
        font=font(size, "bold" if kind in ("primary", "soft") else "normal"),
        bg=bg,
        fg=fg,
        activebackground=hover_bg,
        activeforeground=hover_fg,
        relief="flat",
        overrelief="flat",
        bd=0,
        highlightthickness=1 if has_border else 0,
        highlightbackground=COLORS["line"],
        highlightcolor=COLORS["primary"],
        padx=padx,
        pady=pady,
        cursor="hand2",
        takefocus=True,
    )
    button._wordpop_palette = (bg, hover_bg, fg, hover_fg)  # type: ignore[attr-defined]

    def on_enter(_event):
        if str(button["state"]) != "disabled":
            button.configure(background=hover_bg, foreground=hover_fg)

    def on_leave(_event):
        if str(button["state"]) != "disabled":
            button.configure(background=bg, foreground=fg)

    button.bind("<Enter>", on_enter)
    button.bind("<Leave>", on_leave)
    if kwargs:
        button.configure(**kwargs)
    return button


def make_checkbutton(
    parent: tk.Misc,
    text: str,
    variable: tk.BooleanVar,
    command: Optional[Callable[[], None]] = None,
    *,
    bg: Optional[str] = None,
    size: int = 10,
    **kwargs,
) -> tk.Checkbutton:
    background = bg or COLORS["card"]
    return tk.Checkbutton(
        parent,
        text=text,
        variable=variable,
        command=command,
        font=font(size),
        bg=background,
        fg=COLORS["ink"],
        activebackground=background,
        activeforeground=COLORS["primary_text"],
        selectcolor=COLORS["white"],
        highlightthickness=0,
        bd=0,
        anchor="w",
        padx=0,
        pady=4,
        cursor="hand2",
        takefocus=True,
        **kwargs,
    )


def make_radiobutton(
    parent: tk.Misc,
    text: str,
    variable: tk.StringVar,
    value: str,
    *,
    bg: Optional[str] = None,
    size: int = 10,
    **kwargs,
) -> tk.Radiobutton:
    background = bg or COLORS["card"]
    return tk.Radiobutton(
        parent,
        text=text,
        variable=variable,
        value=value,
        font=font(size),
        bg=background,
        fg=COLORS["ink"],
        activebackground=background,
        activeforeground=COLORS["primary_text"],
        selectcolor=COLORS["white"],
        highlightthickness=0,
        bd=0,
        anchor="w",
        padx=0,
        pady=3,
        cursor="hand2",
        takefocus=True,
        **kwargs,
    )


def make_card(parent: tk.Misc, *, bg: Optional[str] = None, bg_outer: Optional[str] = None, pad: int = 0):
    outer = tk.Frame(
        parent,
        bg=bg or COLORS["card"],
        highlightbackground=COLORS["line"],
        highlightthickness=1,
        bd=0,
    )
    body = tk.Frame(outer, bg=bg or COLORS["card"])
    body.pack(fill="both", expand=True, padx=pad, pady=pad)
    return outer, body
