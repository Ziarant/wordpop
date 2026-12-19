"""SQLite-backed learning history, spaced repetition and memory curves."""

from __future__ import annotations

import math
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from .models import ALL_LEVELS, WordEntry
from .paths import database_file


# Leitner-style boxes.  A wrong answer sends a word back to box 0 (short
# interval); every correct answer moves it one box forward.
BOX_INTERVALS_SECONDS: Dict[int, int] = {
    0: 10 * 60,
    1: 24 * 60 * 60,
    2: 3 * 24 * 60 * 60,
    3: 7 * 24 * 60 * 60,
    4: 14 * 24 * 60 * 60,
}
MAX_BOX = 4
MASTERED_BOX = 3
KNOWN_INTERVAL_SECONDS = 30 * 24 * 60 * 60

# Personal spacing multiplier.  Correct answers lengthen future intervals a
# little; wrong answers shorten them.  The memory curve uses the same interval
# so "due now" always corresponds to the target retention of 75%.
EASE_MIN = 0.7
EASE_MAX = 1.6
EASE_CORRECT_STEP = 0.10
EASE_WRONG_STEP = 0.15
MEMORY_TARGET_RETENTION = 0.75
_LOG2_TARGET = math.log2(1.0 / MEMORY_TARGET_RETENTION)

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
    known: bool = False
    known_at: Optional[float] = None
    ease: float = 1.0
    lapses: int = 0


def effective_interval_seconds(progress: Progress) -> float:
    """Planned spacing for the current memory state."""

    if progress.known:
        return float(KNOWN_INTERVAL_SECONDS)
    box = min(max(int(progress.box), 0), MAX_BOX)
    ease = min(max(float(progress.ease), EASE_MIN), EASE_MAX)
    return BOX_INTERVALS_SECONDS[box] * ease


def half_life_days(progress: Progress) -> float:
    """Model half-life such that recall hits the target at the due time."""

    return (effective_interval_seconds(progress) / 86400.0) / _LOG2_TARGET


def retention_at(progress: Progress, when: float) -> float:
    """Predicted recall probability at timestamp ``when``.

    ``R(t) = 0.5 ** (elapsed_days / half_life_days)``.  After a review resets
    the memory, retention starts at 100% and drops to the target (75%) when
    the word becomes due.
    """

    elapsed_days = max(0.0, (float(when) - progress.last_seen) / 86400.0)
    value = 0.5 ** (elapsed_days / max(half_life_days(progress), 1e-6))
    return max(0.0, min(1.0, value))


def memory_curve(
    progress: Optional[Progress],
    now: float,
    *,
    past_days: float = 5.0,
    future_days: float = 14.0,
    samples: int = 140,
) -> Optional[Dict[str, object]]:
    """Sample a word's retention curve around ``now``.

    X values are day offsets from now (negative = past, positive = future).
    Unseen words have no curve yet and return ``None``.
    """

    if progress is None:
        return None
    samples = max(2, int(samples))
    past_days = max(0.0, float(past_days))
    future_days = max(1.0, float(future_days))
    start = float(now) - past_days * 86400.0
    end = float(now) + future_days * 86400.0
    points = []
    for index in range(samples + 1):
        timestamp = start + (end - start) * index / samples
        points.append(((timestamp - now) / 86400.0, retention_at(progress, timestamp)))
    return {
        "points": points,
        "half_life_days": half_life_days(progress),
        "current_retention": retention_at(progress, now),
        "due_in_days": (progress.due_at - float(now)) / 86400.0,
        "target_retention": MEMORY_TARGET_RETENTION,
        "past_days": past_days,
        "future_days": future_days,
    }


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
                due_at REAL NOT NULL,
                known INTEGER NOT NULL DEFAULT 0,
                known_at REAL,
                ease REAL NOT NULL DEFAULT 1.0,
                lapses INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        self._migrate()
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS review_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word TEXT NOT NULL,
                at REAL NOT NULL,
                kind TEXT NOT NULL,
                correct INTEGER,
                box_after INTEGER NOT NULL,
                ease_after REAL NOT NULL,
                due_after REAL NOT NULL
            )
            """
        )
        self.connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_review_events_word_at "
            "ON review_events(word, at)"
        )
        self.connection.commit()

    def _migrate(self) -> None:
        """Add v0.2 columns in-place so v0.1 progress databases keep working."""

        existing = {
            row["name"] for row in self.connection.execute("PRAGMA table_info(progress)")
        }
        columns = (
            ("known", "known INTEGER NOT NULL DEFAULT 0"),
            ("known_at", "known_at REAL"),
            ("ease", "ease REAL NOT NULL DEFAULT 1.0"),
            ("lapses", "lapses INTEGER NOT NULL DEFAULT 0"),
        )
        for name, ddl in columns:
            if name not in existing:
                self.connection.execute(f"ALTER TABLE progress ADD COLUMN {ddl}")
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
            known=bool(row["known"]),
            known_at=float(row["known_at"]) if row["known_at"] is not None else None,
            ease=float(row["ease"]),
            lapses=int(row["lapses"]),
        )

    def get_progress(self, word: str) -> Optional[Progress]:
        row = self.connection.execute(
            "SELECT * FROM progress WHERE word = ?", (word.lower(),)
        ).fetchone()
        return self._row_to_progress(row) if row else None

    def all_progress(self) -> Dict[str, Progress]:
        rows = self.connection.execute("SELECT * FROM progress").fetchall()
        return {row["word"]: self._row_to_progress(row) for row in rows}

    def _upsert(self, progress: Progress) -> None:
        self.connection.execute(
            """
            INSERT INTO progress (
                word, box, times_seen, times_correct, last_seen, due_at,
                known, known_at, ease, lapses
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(word) DO UPDATE SET
                box = excluded.box,
                times_seen = excluded.times_seen,
                times_correct = excluded.times_correct,
                last_seen = excluded.last_seen,
                due_at = excluded.due_at,
                known = excluded.known,
                known_at = excluded.known_at,
                ease = excluded.ease,
                lapses = excluded.lapses
            """,
            (
                progress.word,
                progress.box,
                progress.times_seen,
                progress.times_correct,
                progress.last_seen,
                progress.due_at,
                int(progress.known),
                progress.known_at,
                progress.ease,
                progress.lapses,
            ),
        )

    def _log_event(
        self, progress: Progress, kind: str, at: float, correct: Optional[bool]
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO review_events (
                word, at, kind, correct, box_after, ease_after, due_after
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                progress.word,
                float(at),
                kind,
                None if correct is None else int(bool(correct)),
                progress.box,
                progress.ease,
                progress.due_at,
            ),
        )

    def record_answer(self, word: str, correct: bool, now: Optional[float] = None) -> Progress:
        key = word.lower()
        timestamp = time.time() if now is None else float(now)
        previous = self.get_progress(key)
        # Answering a known word through a direct API call turns it back into a
        # learning word; normal sessions never schedule known words.
        was_known = bool(previous and previous.known)
        old_box = previous.box if previous and not was_known else 0
        old_ease = previous.ease if previous else 1.0
        if correct:
            new_box = min(old_box + 1, MAX_BOX) if previous and not was_known else 1
            new_ease = min(EASE_MAX, old_ease + EASE_CORRECT_STEP)
        else:
            new_box = 0
            new_ease = max(EASE_MIN, old_ease - EASE_WRONG_STEP)
        times_seen = (previous.times_seen if previous else 0) + 1
        times_correct = (previous.times_correct if previous else 0) + (1 if correct else 0)
        lapses = (previous.lapses if previous else 0) + (0 if correct else 1)
        due_at = timestamp + int(round(BOX_INTERVALS_SECONDS[new_box] * new_ease))
        progress = Progress(
            word=key,
            box=new_box,
            times_seen=times_seen,
            times_correct=times_correct,
            last_seen=timestamp,
            due_at=due_at,
            known=False,
            known_at=None,
            ease=round(new_ease, 6),
            lapses=lapses,
        )
        self._upsert(progress)
        self._log_event(progress, "answer", timestamp, correct)
        self.connection.commit()
        return progress

    def mark_known(self, word: str, now: Optional[float] = None) -> Progress:
        """Mark a word as familiar and remove it from normal review sessions."""

        key = word.lower()
        timestamp = time.time() if now is None else float(now)
        previous = self.get_progress(key)
        ease = max(previous.ease if previous else 1.0, 1.3)
        ease = min(EASE_MAX, ease)
        progress = Progress(
            word=key,
            box=MAX_BOX,
            times_seen=previous.times_seen if previous else 0,
            times_correct=previous.times_correct if previous else 0,
            last_seen=timestamp,
            due_at=timestamp + KNOWN_INTERVAL_SECONDS,
            known=True,
            known_at=timestamp,
            ease=ease,
            lapses=previous.lapses if previous else 0,
        )
        self._upsert(progress)
        self._log_event(progress, "known", timestamp, None)
        self.connection.commit()
        return progress

    def unmark_known(self, word: str, now: Optional[float] = None) -> Optional[Progress]:
        """Return a known word to the review queue (due immediately)."""

        key = word.lower()
        timestamp = time.time() if now is None else float(now)
        previous = self.get_progress(key)
        if previous is None:
            return None
        if not previous.known:
            return previous
        progress = Progress(
            word=key,
            box=1,
            times_seen=previous.times_seen,
            times_correct=previous.times_correct,
            last_seen=timestamp,
            due_at=timestamp,
            known=False,
            known_at=None,
            ease=1.0,
            lapses=previous.lapses,
        )
        self._upsert(progress)
        self._log_event(progress, "unmark", timestamp, None)
        self.connection.commit()
        return progress

    def events_for(self, word: str, limit: int = 50) -> List[Dict[str, object]]:
        rows = self.connection.execute(
            """
            SELECT * FROM (
                SELECT * FROM review_events
                WHERE word = ?
                ORDER BY at DESC, id DESC
                LIMIT ?
            )
            ORDER BY at ASC, id ASC
            """,
            (word.lower(), int(limit)),
        ).fetchall()
        events: List[Dict[str, object]] = []
        for row in rows:
            correct = row["correct"]
            events.append(
                {
                    "word": row["word"],
                    "at": float(row["at"]),
                    "kind": row["kind"],
                    "correct": None if correct is None else bool(correct),
                    "box_after": int(row["box_after"]),
                    "ease_after": float(row["ease_after"]),
                    "due_after": float(row["due_after"]),
                }
            )
        return events

    def select_session(
        self,
        entries: Sequence[WordEntry],
        limit: int,
        *,
        force: bool = False,
        now: Optional[float] = None,
    ) -> List[WordEntry]:
        """Pick due reviews first, then new words; known words are skipped.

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
            if item is not None and item.known:
                continue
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
        self.connection.execute("DELETE FROM review_events")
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
                "known": 0,
                "attempts": 0,
                "correct": 0,
                "accuracy": 0.0,
            }
            for level in ALL_LEVELS
        }
        attempts = correct = mastered = seen_count = due_now = known_count = 0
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
            if item.known:
                known_count += 1
                mastered += 1
                bucket["known"] += 1
            elif item.box >= MASTERED_BOX:
                mastered += 1
                if item.due_at <= timestamp:
                    due_now += 1
            elif item.due_at <= timestamp:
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
            "known": known_count,
            "due_now": due_now,
            "by_level": {level: by_level[level] for level in levels_present},
            "recorded_words": len(progress),
        }

    def memory_snapshot(
        self,
        entries: Sequence[WordEntry],
        now: Optional[float] = None,
        days: int = 7,
    ) -> Dict[str, object]:
        """Overall memory health and a simple upcoming-review forecast."""

        timestamp = time.time() if now is None else float(now)
        progress = self.all_progress()
        unique: Dict[str, WordEntry] = {}
        for entry in entries:
            unique.setdefault(entry.key, entry)
        learning: List[Progress] = []
        known_count = 0
        unseen_count = 0
        for key in unique:
            item = progress.get(key)
            if item is None:
                unseen_count += 1
            elif item.known:
                known_count += 1
            else:
                learning.append(item)
        retentions = [retention_at(item, timestamp) for item in learning]
        average = sum(retentions) / len(retentions) if retentions else 0.0
        at_risk = sum(1 for value in retentions if value < 0.6)
        review_due = sum(1 for item in learning if item.due_at <= timestamp)
        forecast: List[Dict[str, object]] = []
        horizon = timestamp + days * 86400.0
        for offset in range(days):
            if offset == 0:
                label = "今天"
                count = sum(1 for item in learning if item.due_at <= timestamp + 86400.0)
            else:
                start = timestamp + offset * 86400.0
                end = start + 86400.0
                label = "明天" if offset == 1 else time.strftime("%m-%d", time.localtime(start))
                count = sum(1 for item in learning if start < item.due_at <= min(end, horizon))
            forecast.append({"label": label, "count": count})
        return {
            "learning_count": len(learning),
            "known_count": known_count,
            "unseen_count": unseen_count,
            "review_due": review_due,
            "avg_retention": average,
            "at_risk": at_risk,
            "forecast": forecast,
            "future_days_total": sum(int(item["count"]) for item in forecast),
        }


def review_label(box: int) -> str:
    return REVIEW_LABELS.get(min(max(int(box), 0), MAX_BOX), "稍后")
