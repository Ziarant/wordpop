"""Filesystem locations used by WordPop."""

from __future__ import annotations

import os
from pathlib import Path


APP_DIR_NAME = "WordPop"


def app_home() -> Path:
    """Return the per-user data directory, creating it when needed.

    ``WORDPOP_HOME`` is useful for tests, demos and portable setups.  Keeping
    this override in the environment means no machine-specific path is ever
    written into the repository.
    """

    override = os.environ.get("WORDPOP_HOME", "").strip()
    if override:
        base = Path(override).expanduser()
    elif os.name == "nt":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) / APP_DIR_NAME if appdata else Path.home() / "AppData" / "Roaming" / APP_DIR_NAME
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg) / "wordpop" if xdg else Path.home() / ".config" / "wordpop"
    base.mkdir(parents=True, exist_ok=True)
    return base


def settings_file() -> Path:
    return app_home() / "settings.json"


def database_file() -> Path:
    return app_home() / "progress.db"


def custom_packs_dir() -> Path:
    path = app_home() / "packs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def asset_file(name: str) -> Path:
    """Locate a bundled asset in source checkouts and PyInstaller builds."""

    import sys

    candidates = []
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        candidates.append(Path(bundle_dir) / "assets" / name)
    candidates.append(Path(__file__).resolve().parent.parent / "assets" / name)
    candidates.append(Path(__file__).resolve().parent / "assets" / name)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[-1]

