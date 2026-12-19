"""User settings persistence."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import BUILTIN_PACK_IDS, TARGET_LEVELS
from .paths import settings_file


SCHEMA_VERSION = 1
POPUP_POSITIONS = ("bottom_right", "center")


@dataclass
class Settings:
    enabled_packs: List[str] = field(
        default_factory=lambda: list(BUILTIN_PACK_IDS)
    )
    custom_packs: List[Dict[str, str]] = field(default_factory=list)
    levels: List[str] = field(default_factory=lambda: list(TARGET_LEVELS))
    session_size: int = 5
    interval_minutes: int = 30
    snooze_minutes: int = 10
    reminders_enabled: bool = True
    always_on_top: bool = True
    popup_position: str = "bottom_right"
    sound_enabled: bool = True
    launch_at_login: bool = False
    schema_version: int = SCHEMA_VERSION

    def validate(self) -> List[str]:
        errors: List[str] = []
        if not isinstance(self.enabled_packs, list) or not all(
            isinstance(item, str) and item.strip() for item in self.enabled_packs
        ):
            errors.append("enabled_packs 必须是词库 ID 列表")
        if not isinstance(self.custom_packs, list):
            errors.append("custom_packs 必须是列表")
        else:
            for index, ref in enumerate(self.custom_packs):
                if not isinstance(ref, dict):
                    errors.append(f"custom_packs[{index}] 必须是对象")
                    continue
                if not all(
                    isinstance(ref.get(key), str) and ref.get(key, "").strip()
                    for key in ("id", "name", "file")
                ):
                    errors.append(f"custom_packs[{index}] 缺少 id / name / file")
                elif Path(ref["file"]).name != ref["file"]:
                    errors.append(f"custom_packs[{index}].file 只能是文件名")
        if not isinstance(self.levels, list) or not self.levels:
            errors.append("至少选择一个目标难度")
        else:
            invalid = [level for level in self.levels if level not in TARGET_LEVELS]
            if invalid:
                errors.append("包含不支持的难度：" + ", ".join(map(str, invalid)))
            if len(set(self.levels)) != len(self.levels):
                errors.append("难度列表不能重复")
        if not isinstance(self.session_size, int) or not 3 <= self.session_size <= 12:
            errors.append("每轮题数必须在 3–12 之间")
        if not isinstance(self.interval_minutes, int) or not 1 <= self.interval_minutes <= 240:
            errors.append("提醒间隔必须在 1–240 分钟之间")
        if not isinstance(self.snooze_minutes, int) or not 1 <= self.snooze_minutes <= 120:
            errors.append("稍后提醒必须在 1–120 分钟之间")
        for name in ("reminders_enabled", "always_on_top", "sound_enabled", "launch_at_login"):
            if not isinstance(getattr(self, name), bool):
                errors.append(f"{name} 必须是布尔值")
        if self.popup_position not in POPUP_POSITIONS:
            errors.append("popup_position 只能是 bottom_right 或 center")
        if self.schema_version != SCHEMA_VERSION:
            errors.append(f"不支持的配置版本：{self.schema_version}")
        return errors

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "Settings":
        if not isinstance(raw, dict):
            raise ValueError("settings.json 顶层必须是对象")
        known = {f for f in cls.__dataclass_fields__}
        data = {key: value for key, value in raw.items() if key in known}
        settings = cls(**data)
        # JSON may carry floats; only real integers are accepted on save, so
        # normalising obvious integral numbers here makes hand-edited files work.
        for name in ("session_size", "interval_minutes", "snooze_minutes", "schema_version"):
            value = getattr(settings, name)
            if isinstance(value, float) and value.is_integer():
                setattr(settings, name, int(value))
        levels = getattr(settings, "levels", None)
        if isinstance(levels, list):
            order = {level: index for index, level in enumerate(TARGET_LEVELS)}
            if all(level in order for level in levels):
                settings.levels = sorted(set(levels), key=lambda item: order[item])
        return settings


def default_settings() -> Settings:
    return Settings()


def load_settings(path: Optional[Path] = None) -> Settings:
    target = path or settings_file()
    if not target.exists():
        return default_settings()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        settings = Settings.from_dict(raw)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return default_settings()
    return settings if not settings.validate() else default_settings()


def save_settings(settings: Settings, path: Optional[Path] = None) -> None:
    errors = settings.validate()
    if errors:
        raise ValueError("；".join(errors))
    target = path or settings_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".tmp")
    temp.write_text(
        json.dumps(settings.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(str(temp), str(target))
