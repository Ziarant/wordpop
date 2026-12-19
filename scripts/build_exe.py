#!/usr/bin/env python3
"""Build dist/WordPop.exe on Windows using PyInstaller."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build WordPop.exe on Windows")
    parser.add_argument(
        "--dist-dir",
        default="dist",
        help="Output directory (default: dist). Use another folder if an older EXE is running.",
    )
    args = parser.parse_args()
    if sys.platform != "win32":
        print("WordPop.exe 需要在 Windows 上构建。", file=sys.stderr)
        return 2
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print(
            "缺少 PyInstaller。请先运行：python -m pip install pyinstaller==6.22.3",
            file=sys.stderr,
        )
        return 2
    assets = ROOT / "assets"
    packs = ROOT / "wordpop" / "builtin_packs"
    icon = assets / "wordpop.ico"
    for required in (assets, packs, icon, ROOT / "run_wordpop.py"):
        if not required.exists():
            print(f"缺少构建资源：{required}", file=sys.stderr)
            return 2
    dist = Path(args.dist_dir)
    if not dist.is_absolute():
        dist = ROOT / dist
    build = ROOT / "build"
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "WordPop",
        "--icon",
        str(icon),
        "--add-data",
        f"{assets};assets",
        "--add-data",
        f"{packs};wordpop\\builtin_packs",
        "--distpath",
        str(dist),
        "--workpath",
        str(build / "work"),
        "--specpath",
        str(build / "spec"),
        str(ROOT / "run_wordpop.py"),
    ]
    print("Building WordPop.exe ...")
    subprocess.run(command, cwd=str(ROOT), check=True)
    exe = dist / "WordPop.exe"
    digest = sha256(exe)
    print(f"Built {exe} ({exe.stat().st_size} bytes)")
    print(f"SHA256 {digest}")
    (dist / "WordPop.exe.sha256").write_text(
        f"SHA256 (WordPop.exe) = {digest}\n", encoding="ascii"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
