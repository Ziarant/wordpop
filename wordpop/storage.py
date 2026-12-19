"""SQLite-backed learning history and spaced-repetition scheduling."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

from .models import ALL_LEVELS, WordEntry
from .paths import database_file


# Leitner-style boxes.  A wrong answer sends a word back to box 0 (retry in
# ten minutes); every correct answer moves it one box forward.
BOX_INTERVALS_SECONDS: Dict[int, int] = {
    0: 10 * 60,
    1: 24 * 60 * 60,
    2: 3 * 24 * 60 * 60,
    3: 7 * 24 * 60 * 60,
    4: 14 * 24 * 60 * 60,
}
MAX_BOX = 4
MASTERED_BOX = 3
REVIEW_LABELS: Dict[int, str] = {
    0: "约 10 分钟后",
    1: "明天",
    2: "3 天后",
    3: "7 天后",
    4: "14 天后",
}


@dataclass(frozen=True)
class Progress:
    word: str
    box: int
    times_seen: int
    times_correct: int
    last_seen: float
    due_at: float


class Storage:
    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else database_file()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(self.path))
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS progress (
                word TEXT PRIMARY KEY,
                box INTEGER NOT NULL DEFAULT 0,
                times_seen INTEGER NOT NULL DEFAULT 0,
                times_correct INTEGER NOT NULL DEFAULT 0,
                last_seen REAL NOT NULL,
                due_at REAL NOT NULL
            )
            """
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    @staticmethod
    def _row_to_progress(row: sqlite3.Row) -> Progress:
        return Progress(
            word=row["word"],
            box=int(row["box"]),
            times_seen=int(row["times_seen"]),
            times_correct=int(row["times_correct"]),
            last_seen=float(row["last_seen"]),
            due_at=float(row["due_at"]),
        )

    def get_progress(self, word: str) -> Optional[Progress]:
        row = self.connection.execute(
            "SELECT * FROM progress WHERE word = ?", (word.lower(),)
        ).fetchone()
        return self._row_to_progress(row) if row else None

    def all_progress(self) -> Dict[str, Progress]:
        rows = self.connection.execute("SELECT * FROM progress").fetchall()
        return {row["word"]: self._row_to_progress(row) for row in rows}

    def record_answer(self, word: str, correct: bool, now: Optional[float] = None) -> Progress:
        key = word.lower()
        timestamp = time.time() if now is None else float(now)
        previous = self.get_progress(key)
        old_box = previous.box if previous else 0
        new_box = min(old_box + 1, MAX_BOX) if correct else 0
        if previous is None and correct:
            new_box = 1
        times_seen = (previous.times_seen if previous else 0) + 1
        times_correct = (previous.times_correct if previous else 0) + (1 if correct else 0)
        due_at = timestamp + BOX_INTERVALS_SECONDS[new_box]
        self.connection.execute(
            """
            INSERT INTO progress (word, box, times_seen, times_correct, last_seen, due_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(word) DO UPDATE SET
                box = excluded.box,
                times_seen = excluded.times_seen,
                times_correct = excluded.times_correct,
                last_seen = excluded.last_seen,
                due_at = excluded.due_at
            """,
            (key, new_box, times_seen, times_correct, timestamp, due_at),
        )
        self.connection.commit()
        return Progress(key, new_box, times_seen, times_correct, timestamp, due_at)

    def select_session(
        self,
        entries: Sequence[WordEntry],
        limit: int,
        *,
        force: bool = False,
        now: Optional[float] = None,
    ) -> List[WordEntry]:
        """Pick due reviews first, then new words.

        ``force`` (manual practice) also fills remaining seats with words whose
        next review is still in the future, earliest due first.
        """

        if limit <= 0:
            return []
        timestamp = time.time() if now is None else float(now)
        progress = self.all_progress()
        order = {entry.key: index for index, entry in enumerate(entries)}
        due_seen = []
        new_entries = []
        future_entries = []
        for entry in entries:
            item = progress.get(entry.key)
            if item is None:
                new_entries.append(entry)
            elif item.due_at <= timestamp:
                due_seen.append((item.due_at, order[entry.key], entry))
            else:
                future_entries.append((item.due_at, order[entry.key], entry))
        due_seen.sort(key=lambda item: (item[0], item[1]))
        future_entries.sort(key=lambda item: (item[0], item[1]))
        ordered = [item[2] for item in due_seen] + new_entries
        if force:
            ordered += [item[2] for item in future_entries]
        selected: List[WordEntry] = []
        selected_keys = set()
        for entry in ordered:
            if entry.key in selected_keys:
                continue
            selected.append(entry)
            selected_keys.add(entry.key)
            if len(selected) >= limit:
                break
        return selected

    def reset_progress(self) -> None:
        self.connection.execute("DELETE FROM progress")
        self.connection.commit()

    def stats(self, entries: Sequence[WordEntry], now: Optional[float] = None) -> Dict[str, object]:
        """Summarize progress for the current playable pool."""

        timestamp = time.time() if now is None else float(now)
        progress = self.all_progress()
        unique: Dict[str, WordEntry] = {}
        for entry in entries:
            unique.setdefault(entry.key, entry)
        by_level = {
            level: {
                "words": 0,
                "seen": 0,
                "attempts": 0,
                "correct": 0,
                "accuracy": 0.0,
            }
            for level in ALL_LEVELS
        }
        attempts = correct = mastered = seen_count = due_now = 0
        for key, entry in unique.items():
            bucket = by_level[entry.level]
            bucket["words"] += 1
            item = progress.get(key)
            if item is None:
                due_now += 1
                continue
            seen_count += 1
            attempts += item.times_seen
            correct += item.times_correct
            bucket["seen"] += 1
            bucket["attempts"] += item.times_seen
            bucket["correct"] += item.times_correct
            if item.box >= MASTERED_BOX:
                mastered += 1
            if item.due_at <= timestamp:
                due_now += 1
        for bucket in by_level.values():
            if bucket["attempts"]:
                bucket["accuracy"] = bucket["correct"] / bucket["attempts"]
        levels_present = [level for level in ALL_LEVELS if by_level[level]["words"] > 0]
        return {
            "pool_size": len(unique),
            "seen_count": seen_count,
            "attempts": attempts,
            "correct": correct,
            "accuracy": (correct / attempts) if attempts else 0.0,
            "mastered": mastered,
            "due_now": due_now,
            "by_level": {level: by_level[level] for level in levels_present},
            "recorded_words": len(progress),
        }


def review_label(box: int) -> str:
    return REVIEW_LABELS.get(min(max(int(box), 0), MAX_BOX), "稍后")

