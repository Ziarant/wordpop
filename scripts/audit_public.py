#!/usr/bin/env python3
"""Scan files that would become public for secrets and personal data.

The script reports only file names, line numbers and rule labels.  It never
prints a matched value, so running it in CI or a shared terminal cannot leak a
token.  This is a guard rail, not a replacement for reviewing screenshots and
the staged diff before publishing.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple


ALLOWED_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "users.noreply.github.com",
}
BINARY_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".exe",
    ".dll",
    ".zip",
    ".gz",
    ".7z",
    ".pdf",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".db",
    ".sqlite",
    ".sqlite3",
    ".pyc",
    ".pyd",
    ".so",
    ".dylib",
}
FORBIDDEN_NAME_PARTS = {
    ".env",
    ".sanitize-denylist",
    "settings.json",
    "progress.db",
}
FORBIDDEN_SUFFIXES = {
    ".db",
    ".sqlite",
    ".sqlite3",
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".pyc",
    ".tmp",
}

EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# (label, regex, kind).  "email" needs a domain allowlist check; "regex" does not.
_RAW_RULES: Sequence[Tuple[str, str, str]] = (
    (
        "GitHub 令牌",
        r"(?<![A-Za-z0-9_])(?:gh[pousr]_[A-Za-z0-9]{20,255}|github_pat_[A-Za-z0-9_]{20,255})(?![A-Za-z0-9_])",
        "regex",
    ),
    ("私钥块", r"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----", "regex"),
    ("AWS 访问密钥", r"(?<![A-Z0-9])AKIA[0-9A-Z]{16}(?![A-Z0-9])", "regex"),
    ("疑似 API 密钥", r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{24,}", "regex"),
    ("Slack 令牌", r"(?<![A-Za-z0-9-])xox[baprs]-[A-Za-z0-9-]{10,}", "regex"),
    ("Google API 密钥", r"(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{30,}", "regex"),
    ("Bearer 字面令牌", r"(?i)Authorization\s*:\s*Bearer\s+[A-Za-z0-9._~+/-]{20,}=*", "regex"),
    ("URL 中疑似内嵌凭据", r"https?://[^/\s:@]+:[^/\s@]+@[^/\s]+", "regex"),
    ("邮箱地址", EMAIL_RE.pattern, "email"),
    (
        "Windows 用户目录",
        r"(?i)(?<![A-Za-z])[A-Z]:\\Users\\(?!<|Public(?:\\|$)|Default(?:\\|$))[^\\\s\"'<>]+",
        "regex",
    ),
    (
        "POSIX 用户目录",
        r"(?<![\w.])/(?:home|Users)/(?!<|runner/|user/|example/|shared/)[A-Za-z0-9._-]+",
        "regex",
    ),
    (
        "私有网段 IP",
        r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![\d.])",
        "regex",
    ),
)
RULES = tuple((label, re.compile(pattern), kind) for label, pattern, kind in _RAW_RULES)


def email_is_allowed(address: str) -> bool:
    if address.lower() == "noreply@github.com":
        return True
    domain = address.rsplit("@", 1)[-1].lower()
    return domain in ALLOWED_EMAIL_DOMAINS


def scan_text(
    text: str, sensitive_terms: Sequence[str] = ()
) -> List[Tuple[int, str]]:
    """Return sorted (line_number, rule_label) findings for a block of text."""

    findings: List[Tuple[int, str]] = []
    lowered_terms = [term.casefold() for term in sensitive_terms if term]
    for line_number, line in enumerate(text.splitlines(), start=1):
        for label, regex, kind in RULES:
            if kind == "email":
                for match in regex.finditer(line):
                    if not email_is_allowed(match.group(0)):
                        findings.append((line_number, label))
                        break
            elif regex.search(line):
                findings.append((line_number, label))
        lowered = line.casefold()
        for index, term in enumerate(lowered_terms, start=1):
            if term in lowered:
                findings.append((line_number, f"本地敏感词 #{index}"))
    return sorted(set(findings))


def is_forbidden_path(relative_path: str) -> bool:
    path = Path(relative_path)
    parts = [part.lower() for part in path.parts]
    name = parts[-1] if parts else ""
    if "__pycache__" in parts or ".git" in parts:
        return False
    safe_env_templates = {".env.example", ".env.sample", ".env.template"}
    if name in FORBIDDEN_NAME_PARTS or (name.startswith(".env.") and name not in safe_env_templates):
        return True
    if name == ".sanitize-denylist":
        return True
    return path.suffix.lower() in FORBIDDEN_SUFFIXES


def _run_git(root: Path, *args: str) -> Optional[str]:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.decode("utf-8", errors="replace")


def _git_config(scope: str, key: str) -> str:
    args = ["config"]
    if scope == "global":
        args.append("--global")
    args.extend(["--get", key])
    completed = subprocess.run(
        ["git", *args], capture_output=True, check=False, text=True, encoding="utf-8", errors="replace"
    )
    return completed.stdout.strip() if completed.returncode == 0 else ""


def _sensitive_terms(root: Path) -> List[str]:
    """Collect local identifiers to look for without storing them in the repo."""

    candidates: List[str] = []
    for value in (
        str(Path.home()),
        str(root.resolve()),
        os.environ.get("USERPROFILE", ""),
        _git_config("global", "user.email"),
        _git_config("global", "user.name"),
    ):
        value = value.strip()
        if value and value not in candidates:
            candidates.append(value)
    return candidates


def _list_files(root: Path, tracked_only: bool) -> Tuple[List[Path], bool]:
    if tracked_only:
        raw = _run_git(root, "ls-files", "-z")
    else:
        raw = _run_git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if raw is not None:
        files = [root / item for item in raw.split("\0") if item]
        return [path for path in files if path.is_file()], True
    # Fallback for source archives without a .git directory.
    skip_dirs = {".git", "__pycache__", ".venv", "venv", "build", "dist", ".pytest_cache"}
    files = []
    for path in root.rglob("*"):
        if not path.is_file() or any(part in skip_dirs for part in path.parts):
            continue
        relative = path.relative_to(root)
        if not relative.parts or relative.parts[0] in skip_dirs:
            continue
        files.append(path)
    return files, False


def scan_repository(
    root: Path, tracked_only: bool = False
) -> Tuple[List[str], List[Tuple[str, int, str]], int]:
    """Return (scanned_relative_paths, findings, skipped_binary_count)."""

    files, _used_git = _list_files(root, tracked_only)
    terms = _sensitive_terms(root)
    findings: List[Tuple[str, int, str]] = []
    scanned: List[str] = []
    skipped_binary = 0
    for path in sorted(files, key=lambda item: str(item).lower()):
        try:
            relative = path.relative_to(root).as_posix()
        except ValueError:
            continue
        if is_forbidden_path(relative):
            findings.append((relative, 0, "禁止公开的文件名或扩展名"))
            continue
        if path.suffix.lower() in BINARY_SUFFIXES:
            skipped_binary += 1
            continue
        try:
            if path.stat().st_size > 2_000_000:
                findings.append((relative, 0, "异常大的文本文件，请人工确认"))
                continue
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            skipped_binary += 1
            continue
        scanned.append(relative)
        for line_number, label in scan_text(text, terms):
            findings.append((relative, line_number, label))
    return scanned, findings, skipped_binary


def audit_git_history(root: Path) -> List[Tuple[str, int, str]]:
    """Check author/committer identity and file names across all commits."""

    findings: List[Tuple[str, int, str]] = []
    format_output = _run_git(
        root,
        "log",
        "--all",
        "--format=%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1e",
    )
    if not format_output:
        return findings
    global_name = _git_config("global", "user.name").casefold()
    global_email = _git_config("global", "user.email").casefold()
    for record in format_output.split("\x1e"):
        fields = record.strip("\r\n\x1f").split("\x1f")
        if len(fields) < 5:
            continue
        commit, author_name, author_email, committer_name, committer_email = fields[:5]
        short = commit[:8]
        for role, name, email in (
            ("作者", author_name.strip(), author_email.strip()),
            ("提交者", committer_name.strip(), committer_email.strip()),
        ):
            if email and not email_is_allowed(email):
                findings.append((f"git-history:{short}", 0, f"{role}邮箱不是中性/占位地址"))
            if global_email and email.casefold() == global_email:
                findings.append((f"git-history:{short}", 0, f"{role}邮箱与本机全局身份相同"))
            if global_name and name.casefold() == global_name:
                findings.append((f"git-history:{short}", 0, f"{role}姓名与本机全局身份相同"))
    names_output = _run_git(root, "log", "--all", "--pretty=format:", "--name-only")
    if names_output:
        for relative in sorted({line.strip() for line in names_output.splitlines() if line.strip()}):
            if is_forbidden_path(relative):
                findings.append((f"git-history:{relative}", 0, "历史中出现过禁止公开的文件"))
    return sorted(set(findings))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="WordPop 公开发布脱敏审计")
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parent.parent),
        help="仓库根目录（默认：脚本上一级目录）",
    )
    parser.add_argument(
        "--tracked-only", action="store_true", help="只扫描 Git 已跟踪文件"
    )
    parser.add_argument(
        "--history", action="store_true", help="同时检查 Git 提交身份与历史文件名"
    )
    parser.add_argument("--verbose", action="store_true", help="列出扫描过的文件名")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except Exception:
            pass
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"[ERROR] 不是目录：{root}")
        return 2
    scanned, findings, skipped_binary = scan_repository(root, tracked_only=args.tracked_only)
    history_findings = audit_git_history(root) if args.history else []
    if args.verbose:
        for relative in scanned:
            print(f"  scanned  {relative}")
    failures = [f"{path}:{line} [{label}]" for path, line, label in findings + history_findings]
    if failures:
        print(f"[FAIL] 发现 {len(failures)} 项需要人工处理（只显示位置与规则，不显示匹配内容）：")
        for failure in failures:
            print("  " + failure)
        return 1
    print(
        f"[OK] 已扫描 {len(scanned)} 个文本文件，跳过 {skipped_binary} 个二进制文件；"
        + ("含 Git 历史检查；" if args.history else "")
        + "未发现敏感信息。"
    )
    print("提示：二进制/截图无法靠本脚本识别其中的文字，发布前请人工查看。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
