"""Loading, validation and persistence of built-in and custom word packs."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import Settings
from .models import (
    BUILTIN_PACK_IDS,
    PACK_CATEGORIES,
    PackValidationError,
    WordEntry,
    WordPack,
    build_word_entry,
    clean_text,
)
from .paths import custom_packs_dir


SCHEMA_VERSION = 1
BUILTIN_IDS = BUILTIN_PACK_IDS
_PACK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{2,63}$")
CSV_COLUMNS = (
    "word",
    "pos",
    "level",
    "gloss",
    "gloss_level",
    "topic",
    "meaning_zh",
    "example",
)


def builtin_packs_dir() -> Path:
    return Path(__file__).resolve().parent / "builtin_packs"


def _normalize_pack_id(value: Any) -> str:
    raw = clean_text(value).lower()
    if not _PACK_ID_RE.match(raw):
        raise PackValidationError("词库 id 只能包含小写字母、数字、连字符和下划线（3–64 个字符）")
    return raw


def _parse_entries(rows: Any, pack_id: str, pack_name: str) -> List[WordEntry]:
    if not isinstance(rows, list) or not rows:
        raise PackValidationError(f"{pack_name} 必须包含非空的 words 列表")
    words: List[WordEntry] = []
    seen = set()
    for index, raw in enumerate(rows, start=1):
        entry = build_word_entry(raw, pack_id, pack_name, index)
        if entry.key in seen:
            raise PackValidationError(f"{pack_name} 第 {index} 条：单词 “{entry.word}” 重复")
        seen.add(entry.key)
        words.append(entry)
    return words


def _pack_from_mapping(
    raw: Any,
    *,
    pack_id: Optional[str] = None,
    builtin: bool = False,
    fallback_name: str = "自定义词库",
    fallback_description: str = "",
) -> WordPack:
    if not isinstance(raw, dict):
        raise PackValidationError("词库 JSON 顶层必须是对象")
    schema_version = raw.get("schema_version", SCHEMA_VERSION)
    if schema_version != SCHEMA_VERSION:
        raise PackValidationError(f"不支持的词库 schema_version：{schema_version}")
    name = clean_text(raw.get("name")) or fallback_name
    description = clean_text(raw.get("description")) or fallback_description
    if not (1 <= len(name) <= 60):
        raise PackValidationError("词库 name 必须在 1–60 个字符之间")
    if len(description) > 240:
        raise PackValidationError("词库 description 不能超过 240 个字符")
    if builtin:
        if not pack_id:
            raise PackValidationError("内置词库缺少 id")
        resolved_id = _normalize_pack_id(pack_id)
        category = clean_text(raw.get("category")).lower() or "general"
        if category not in ("general", "exam", "domain"):
            raise PackValidationError("内置词库 category 只能是 general / exam / domain")
    else:
        resolved_id = _normalize_pack_id(pack_id or raw.get("id") or "custom-pack")
        # User-imported packs are always grouped as custom in the settings UI.
        category = "custom"
    if category not in PACK_CATEGORIES:
        raise PackValidationError("未知的词库分类")
    words = _parse_entries(raw.get("words"), resolved_id, name)
    # Every entry already carries pack metadata; rebuild once after naming.
    named_words = [
        build_word_entry(entry.to_dict(), resolved_id, name, index)
        for index, entry in enumerate(words, start=1)
    ]
    return WordPack(
        id=resolved_id,
        name=name,
        description=description,
        words=named_words,
        builtin=builtin,
        category=category,
    )


def pack_to_mapping(pack: WordPack) -> Dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "id": pack.id,
        "name": pack.name,
        "description": pack.description,
        "category": pack.category,
        "words": [entry.to_dict() for entry in pack.words],
    }


def pack_ref(pack: WordPack) -> Dict[str, str]:
    return {"id": pack.id, "name": pack.name, "file": f"{pack.id}.json"}


def _custom_pack_id(name: str, digest: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "pack"
    return f"custom-{slug}-{digest}"


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PackValidationError(f"无法读取 JSON：{exc}") from exc


def _read_csv_mapping(path: Path) -> Dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise PackValidationError("CSV 缺少表头")
            fieldnames = [clean_text(name) for name in reader.fieldnames if name]
            missing = [name for name in CSV_COLUMNS[:6] if name not in fieldnames]
            if missing:
                raise PackValidationError("CSV 缺少列：" + ", ".join(missing))
            rows = []
            for row in reader:
                cleaned = {
                    clean_text(key): value
                    for key, value in row.items()
                    if key is not None
                }
                if not any(clean_text(value) for value in cleaned.values()):
                    continue
                rows.append(cleaned)
    except (OSError, UnicodeError, csv.Error) as exc:
        raise PackValidationError(f"无法读取 CSV：{exc}") from exc
    return {
        "schema_version": SCHEMA_VERSION,
        "name": path.stem,
        "description": "从 CSV 导入的自定义词库",
        "words": rows,
    }


def read_custom_pack(path: Path) -> WordPack:
    """Read and validate a user-selected .json or .csv custom pack.

    The returned id is content-addressed so importing the same file twice is
    idempotent and never collides with a built-in pack.
    """

    source = Path(path)
    if not source.exists() or not source.is_file():
        raise PackValidationError("找不到选择的词库文件")
    suffix = source.suffix.lower()
    if suffix == ".json":
        raw = _read_json(source)
    elif suffix == ".csv":
        raw = _read_csv_mapping(source)
    else:
        raise PackValidationError("仅支持 .json 或 .csv 词库文件")

    if isinstance(raw, list):
        mapping: Dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "name": source.stem,
            "description": "导入的自定义词库",
            "words": raw,
        }
    else:
        mapping = dict(raw)
    name = clean_text(mapping.get("name")) or source.stem
    digest = hashlib.sha256(source.read_bytes()).hexdigest()[:8]
    pack_id = _custom_pack_id(name, digest)
    return _pack_from_mapping(
        mapping,
        pack_id=pack_id,
        builtin=False,
        fallback_name=source.stem,
        fallback_description="导入的自定义词库",
    )


def _load_json_pack(path: Path, *, builtin: bool, expected_id: Optional[str] = None) -> WordPack:
    raw = _read_json(path)
    if not isinstance(raw, dict):
        raise PackValidationError("词库 JSON 顶层必须是对象")
    pack_id = expected_id or raw.get("id") or path.stem
    return _pack_from_mapping(
        raw,
        pack_id=pack_id,
        builtin=builtin,
        fallback_name=path.stem,
        fallback_description="",
    )


def load_builtin_packs() -> List[WordPack]:
    packs: List[WordPack] = []
    for pack_id in BUILTIN_IDS:
        path = builtin_packs_dir() / f"{pack_id}.json"
        if not path.exists():
            raise PackValidationError(f"缺少内置词库：{path.name}")
        packs.append(_load_json_pack(path, builtin=True, expected_id=pack_id))
    return packs


def load_all_packs(settings: Settings) -> Tuple[List[WordPack], List[str]]:
    """Load every built-in pack plus all registered custom packs.

    Broken custom files are skipped with a warning rather than preventing the
    whole application from starting.
    """

    packs = load_builtin_packs()
    warnings: List[str] = []
    for ref in settings.custom_packs:
        try:
            filename = Path(str(ref.get("file", ""))).name
            if not filename:
                raise PackValidationError("缺少文件名")
            path = custom_packs_dir() / filename
            pack = _load_json_pack(
                path, builtin=False, expected_id=str(ref.get("id") or path.stem)
            )
            packs.append(pack)
        except (PackValidationError, OSError) as exc:
            warnings.append(f"自定义词库 “{ref.get('name', '未命名')}” 加载失败：{exc}")
    return packs, warnings


def save_custom_pack(pack: WordPack) -> Path:
    if pack.builtin:
        raise PackValidationError("内置词库不能写回自定义词库目录")
    pack_id = _normalize_pack_id(pack.id)
    if not pack_id.startswith("custom-"):
        raise PackValidationError("自定义词库 ID 必须以 custom- 开头")
    target = custom_packs_dir() / f"{pack_id}.json"
    temp = target.with_name(target.name + ".tmp")
    temp.write_text(
        json.dumps(pack_to_mapping(pack), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(str(temp), str(target))
    return target


def delete_custom_pack_file(filename: str) -> bool:
    """Delete a managed custom pack file, refusing paths outside packs dir."""

    safe_name = Path(filename).name
    if not safe_name or safe_name != filename:
        raise PackValidationError("非法词库文件名")
    target = custom_packs_dir() / safe_name
    if target.exists() and target.is_file():
        target.unlink()
        return True
    return False
