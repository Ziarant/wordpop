"""Command-line entry point for WordPop."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from . import __version__


def _stats_json() -> str:
    from .config import load_settings
    from .packs import load_all_packs
    from .quiz import build_pool
    from .storage import Storage

    settings = load_settings()
    packs, warnings = load_all_packs(settings)
    enabled = set(settings.enabled_packs)
    pool = build_pool([pack for pack in packs if pack.id in enabled], settings.levels)
    storage = Storage()
    try:
        stats = storage.stats(pool)
    finally:
        storage.close()
    stats["settings"] = {
        "levels": settings.levels,
        "session_size": settings.session_size,
        "interval_minutes": settings.interval_minutes,
        "reminders_enabled": settings.reminders_enabled,
    }
    stats["warnings"] = warnings
    stats["version"] = __version__
    return json.dumps(stats, ensure_ascii=False, indent=2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wordpop",
        description="WordPop：用 Windows 弹窗和低阶英文释义背单词。",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--settings", action="store_true", help="启动后直接打开设置窗口")
    group.add_argument("--quiz", action="store_true", help="启动后立即来一组")
    group.add_argument("--minimized", action="store_true", help="启动后驻留托盘，按计划弹出（默认行为）")
    parser.add_argument("--stats", action="store_true", help="在终端输出学习统计 JSON 后退出")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.stats:
        print(_stats_json())
        return 0
    if sys.platform != "win32":
        print(
            "提示：WordPop 的弹窗和托盘主要面向 Windows；当前系统会以桌面窗口模式运行。",
            file=sys.stderr,
        )
    import tkinter as tk

    from .app import WordPopApp

    initial_action = "settings" if args.settings else "quiz" if args.quiz else "default"
    root = tk.Tk()
    app = WordPopApp(root, initial_action=initial_action)
    try:
        root.mainloop()
    finally:
        if not app._closing:
            app.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

