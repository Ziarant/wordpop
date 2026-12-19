"""Deterministic multiple-choice generation and grading."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence

from .models import CEFR_ORDER, WordEntry, WordPack


OPTION_COUNT = 4


class QuizUnavailable(RuntimeError):
    """Raised when the selected pool cannot produce a complete question."""


@dataclass(frozen=True)
class Question:
    entry: WordEntry
    options: List[str]
    correct_index: int

    @property
    def correct_option(self) -> str:
        return self.options[self.correct_index]


def build_pool(packs: Iterable[WordPack], levels: Sequence[str]) -> List[WordEntry]:
    """Build the playable pool in pack order, deduplicating target words."""

    active_levels = set(levels)
    pool: List[WordEntry] = []
    seen = set()
    for pack in packs:
        for entry in pack.words:
            if entry.level not in active_levels or entry.key in seen:
                continue
            seen.add(entry.key)
            pool.append(entry)
    return pool


def _select_distractors(
    entry: WordEntry, pool: Sequence[WordEntry], rng: random.Random, count: int
) -> List[WordEntry]:
    others = [c for c in pool if c.key != entry.key and c.gloss.lower() != entry.gloss.lower()]
    # Quality tiers: same part of speech + different topic, then any different
    # topic, then anything that still has a distinct gloss.  Built-in packs
    # almost always satisfy tier one; tiny custom packs still remain usable.
    tiers = [
        [c for c in others if c.pos == entry.pos and c.topic != entry.topic],
        [c for c in others if c.topic != entry.topic],
        others,
    ]
    picked: List[WordEntry] = []
    picked_keys = {entry.key}
    used_topics = {entry.topic}
    used_glosses = {entry.gloss.lower()}

    for tier in tiers:
        if len(picked) >= count:
            break
        priority = {
            c.key: (
                0 if CEFR_ORDER[c.gloss_level] < CEFR_ORDER[entry.level] else 1,
                abs(CEFR_ORDER[c.gloss_level] - CEFR_ORDER[entry.gloss_level]),
                abs(CEFR_ORDER[c.level] - CEFR_ORDER[entry.level]),
                abs(len(c.gloss) - len(entry.gloss)),
                rng.random(),
            )
            for c in tier
        }
        ordered = sorted(tier, key=lambda c: priority[c.key])
        # First prefer one candidate per topic so the three wrong definitions
        # do not collapse into near-synonyms of one another.
        for strict_topics in (True, False):
            for candidate in ordered:
                if len(picked) >= count:
                    break
                if candidate.key in picked_keys:
                    continue
                if candidate.gloss.lower() in used_glosses:
                    continue
                if strict_topics and candidate.topic in used_topics:
                    continue
                picked.append(candidate)
                picked_keys.add(candidate.key)
                used_topics.add(candidate.topic)
                used_glosses.add(candidate.gloss.lower())
    return picked


def make_question(
    entry: WordEntry, pool: Sequence[WordEntry], rng: Optional[random.Random] = None
) -> Question:
    """Create a four-option question for ``entry`` from ``pool``."""

    if entry.key not in {item.key for item in pool}:
        raise QuizUnavailable("目标词不在当前出题池中")
    if len(pool) < OPTION_COUNT:
        raise QuizUnavailable("出题池至少需要 4 个不同的单词")
    generator = rng or random.Random()
    distractors = _select_distractors(entry, pool, generator, OPTION_COUNT - 1)
    if len(distractors) != OPTION_COUNT - 1:
        raise QuizUnavailable("可用于生成干扰释义的单词不足")
    options = [entry.gloss] + [item.gloss for item in distractors]
    generator.shuffle(options)
    correct_index = options.index(entry.gloss)
    return Question(entry=entry, options=options, correct_index=correct_index)


def grade(question: Question, selected_index: int) -> bool:
    if not isinstance(selected_index, int) or isinstance(selected_index, bool):
        raise ValueError("selected_index 必须是整数")
    if not 0 <= selected_index < len(question.options):
        raise ValueError("selected_index 超出选项范围")
    return selected_index == question.correct_index
