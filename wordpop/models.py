"""Domain models shared by the loader, quiz engine and UI."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List


CEFR_ORDER: Dict[str, int] = {"A1": 0, "A2": 1, "B1": 2, "B2": 3, "C1": 4, "C2": 5}
TARGET_LEVELS = ("A2", "B1", "B2", "C1", "C2")
ALL_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
POS_LABELS: Dict[str, str] = {
    "noun": "名词",
    "verb": "动词",
    "adjective": "形容词",
    "adverb": "副词",
}
BUILTIN_PACK_IDS = (
    "core",
    "campus",
    "advanced",
    "cet4",
    "cet6",
    "kaoyan",
    "business",
    "tech",
    "health",
    "environment",
)
PACK_CATEGORIES = ("general", "exam", "domain", "custom")
CATEGORY_LABELS: Dict[str, str] = {
    "general": "通用基础",
    "exam": "考试词汇",
    "domain": "领域词汇",
    "custom": "自定义词库",
}
_POS_ALIASES = {
    "n": "noun",
    "noun": "noun",
    "v": "verb",
    "verb": "verb",
    "adj": "adjective",
    "adjective": "adjective",
    "adv": "adverb",
    "adverb": "adverb",
}
_WORD_RE = re.compile(r"^[a-z][a-z' -]{1,39}$")
_LEVEL_RE = re.compile(r"^[abc][12]$", re.IGNORECASE)


class PackValidationError(ValueError):
    """Raised when a word pack does not satisfy the WordPop schema."""


def clean_text(value: Any) -> str:
    return " ".join(str(value or "").split()).strip()


def normalize_pos(value: Any) -> str:
    raw = clean_text(value).lower()
    if raw not in _POS_ALIASES:
        raise PackValidationError(
            "pos 必须是 noun/verb/adjective/adverb（也可写 n/v/adj/adv）"
        )
    return _POS_ALIASES[raw]


def normalize_level(value: Any, field: str) -> str:
    raw = clean_text(value).upper()
    if not _LEVEL_RE.match(raw) or raw not in CEFR_ORDER:
        raise PackValidationError(f"{field} 必须是 A1–C2 中的一个 CEFR 等级")
    return raw


@dataclass(frozen=True)
class WordEntry:
    word: str
    pos: str
    level: str
    gloss: str
    gloss_level: str
    meaning_zh: str
    example: str
    topic: str
    pack_id: str
    pack_name: str

    @property
    def key(self) -> str:
        return self.word.lower()

    @property
    def pos_label(self) -> str:
        return POS_LABELS.get(self.pos, self.pos)

    def to_dict(self) -> Dict[str, str]:
        """Serialize for custom-pack storage, excluding source metadata."""

        data: Dict[str, str] = {
            "word": self.word,
            "pos": self.pos,
            "level": self.level,
            "gloss": self.gloss,
            "gloss_level": self.gloss_level,
            "topic": self.topic,
        }
        if self.meaning_zh:
            data["meaning_zh"] = self.meaning_zh
        if self.example:
            data["example"] = self.example
        return data


@dataclass
class WordPack:
    id: str
    name: str
    description: str
    words: List[WordEntry]
    builtin: bool = False
    category: str = "general"

    def levels(self) -> List[str]:
        present = {entry.level for entry in self.words}
        return [level for level in ALL_LEVELS if level in present]

    def level_counts(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for entry in self.words:
            counts[entry.level] = counts.get(entry.level, 0) + 1
        return {level: counts[level] for level in ALL_LEVELS if level in counts}


def build_word_entry(raw: Any, pack_id: str, pack_name: str, position: int) -> WordEntry:
    """Validate one raw mapping and return an immutable WordEntry."""

    prefix = f"{pack_name} 第 {position} 条："
    if not isinstance(raw, dict):
        raise PackValidationError(prefix + "每个词条必须是一个对象")

    try:
        word = clean_text(raw.get("word")).lower()
        if not _WORD_RE.match(word):
            raise PackValidationError("word 必须是以英文字母开头的英文单词或短语")
        pos = normalize_pos(raw.get("pos"))
        level = normalize_level(raw.get("level"), "level")
        if level == "A1":
            raise PackValidationError("目标词不能是 A1，因为 A1 没有更简单的释义等级")
        gloss = clean_text(raw.get("gloss"))
        if not (8 <= len(gloss) <= 180):
            raise PackValidationError("gloss 必须是 8–180 个字符的英文释义")
        if any("\u4e00" <= ch <= "\u9fff" for ch in gloss):
            raise PackValidationError("gloss 必须是英文释义，不能包含中文")
        gloss_level = normalize_level(raw.get("gloss_level"), "gloss_level")
        if CEFR_ORDER[gloss_level] >= CEFR_ORDER[level]:
            raise PackValidationError(
                f"gloss_level（{gloss_level}）必须比目标词的 level（{level}）至少低一级"
            )
        topic = clean_text(raw.get("topic")).lower()
        if not (2 <= len(topic) <= 30):
            raise PackValidationError("topic 必须是 2–30 个字符的主题标签")
        meaning_zh = clean_text(raw.get("meaning_zh"))
        if len(meaning_zh) > 80:
            raise PackValidationError("meaning_zh 不能超过 80 个字符")
        example = clean_text(raw.get("example"))
        if len(example) > 300:
            raise PackValidationError("example 不能超过 300 个字符")
    except PackValidationError as exc:
        message = str(exc)
        if message.startswith(prefix):
            raise
        raise PackValidationError(prefix + message) from exc

    return WordEntry(
        word=word,
        pos=pos,
        level=level,
        gloss=gloss,
        gloss_level=gloss_level,
        meaning_zh=meaning_zh,
        example=example,
        topic=topic,
        pack_id=pack_id,
        pack_name=pack_name,
    )
