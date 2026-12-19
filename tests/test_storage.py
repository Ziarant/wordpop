from __future__ import annotations

import math
import sqlite3
import tempfile
import unittest
from pathlib import Path

from wordpop.packs import load_builtin_packs
from wordpop.quiz import build_pool
from wordpop.storage import (
    BOX_INTERVALS_SECONDS,
    EASE_MAX,
    EASE_MIN,
    KNOWN_INTERVAL_SECONDS,
    MASTERED_BOX,
    MEMORY_TARGET_RETENTION,
    Storage,
    half_life_days,
    memory_curve,
    retention_at,
    review_label,
)


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "progress.db"
        self.storage = Storage(self.db_path)
        packs = load_builtin_packs()
        self.pool = build_pool(packs, ["A2", "B1", "B2", "C1", "C2"])
        self.now = 1_000_000.0

    def tearDown(self) -> None:
        self.storage.close()
        self.temp.cleanup()

    def test_database_is_created_and_empty_stats(self) -> None:
        self.assertTrue(self.db_path.exists())
        stats = self.storage.stats(self.pool, now=1000.0)
        self.assertEqual(stats["pool_size"], 252)
        self.assertEqual(stats["attempts"], 0)
        self.assertEqual(stats["accuracy"], 0.0)
        self.assertEqual(stats["mastered"], 0)
        self.assertEqual(stats["known"], 0)
        self.assertEqual(stats["due_now"], 252)
        self.assertEqual(stats["by_level"]["A2"]["words"], 19)
        self.assertEqual(stats["by_level"]["B1"]["words"], 55)
        self.assertEqual(stats["by_level"]["B2"]["words"], 87)
        self.assertEqual(stats["by_level"]["C1"]["words"], 81)
        self.assertEqual(stats["by_level"]["C2"]["words"], 10)
        self.assertEqual(sum(bucket["words"] for bucket in stats["by_level"].values()), 252)

    def test_first_correct_and_first_wrong_intervals_are_personalised(self) -> None:
        now = 10_000.0
        correct = self.storage.record_answer("library", True, now=now)
        self.assertEqual(correct.box, 1)
        self.assertEqual(correct.times_seen, 1)
        self.assertEqual(correct.times_correct, 1)
        self.assertEqual(correct.lapses, 0)
        self.assertFalse(correct.known)
        self.assertAlmostEqual(correct.ease, 1.10)
        self.assertEqual(correct.due_at, now + round(BOX_INTERVALS_SECONDS[1] * 1.10))

        wrong = self.storage.record_answer("recipe", False, now=now)
        self.assertEqual(wrong.box, 0)
        self.assertEqual(wrong.times_seen, 1)
        self.assertEqual(wrong.times_correct, 0)
        self.assertEqual(wrong.lapses, 1)
        self.assertAlmostEqual(wrong.ease, 0.85)
        self.assertEqual(wrong.due_at, now + round(BOX_INTERVALS_SECONDS[0] * 0.85))

    def test_box_progression_caps_ease_and_wrong_resets(self) -> None:
        now = 50_000.0
        progress = None
        for step in range(6):
            progress = self.storage.record_answer("library", True, now=now + step)
            self.assertEqual(progress.box, min(step + 1, 4))
            self.assertAlmostEqual(progress.ease, min(EASE_MAX, 1.0 + 0.10 * (step + 1)))
        assert progress is not None
        self.assertEqual(progress.box, 4)
        self.assertEqual(progress.times_seen, 6)
        self.assertEqual(progress.times_correct, 6)
        reset = self.storage.record_answer("library", False, now=now + 10)
        self.assertEqual(reset.box, 0)
        self.assertEqual(reset.times_seen, 7)
        self.assertEqual(reset.times_correct, 6)
        self.assertEqual(reset.lapses, 1)
        self.assertAlmostEqual(reset.ease, 1.45)
        self.assertEqual(reset.due_at, now + 10 + round(BOX_INTERVALS_SECONDS[0] * 1.45))
        self.assertGreaterEqual(reset.ease, EASE_MIN)

    def test_select_session_prefers_due_reviews_then_new_words(self) -> None:
        now = 100_000.0
        self.storage.record_answer("library", True, now=now - 500)  # future
        self.storage.record_answer("recipe", False, now=now - 1000)  # overdue
        self.storage.record_answer("weather", True, now=now + 4000)  # future
        session = self.storage.select_session(self.pool, 4, now=now)
        self.assertEqual([e.key for e in session], ["recipe", "journey", "habit", "audience"])
        self.assertNotIn("library", [e.key for e in session])
        self.assertNotIn("weather", [e.key for e in session])

    def test_force_fills_with_future_reviews_earliest_first(self) -> None:
        now = 200_000.0
        for key, offset in (("library", 300), ("recipe", 100), ("weather", 200)):
            self.storage.record_answer(key, True, now=now - 90000 + offset)
        # With the personalised 1.1-day interval all three are still future-due
        # at ``now``.  Forced practice appends them after every new word.
        session = self.storage.select_session(self.pool, 500, force=True, now=now)
        self.assertEqual(len(session), 252)
        expected_order = ["recipe", "weather", "library"]
        due_map = {key: self.storage.get_progress(key).due_at for key in expected_order}
        expected_order.sort(key=lambda key: due_map[key])
        self.assertEqual([e.key for e in session[-3:]], expected_order)

    def test_select_session_respects_limit_and_empty_pool(self) -> None:
        self.assertEqual(self.storage.select_session([], 5, now=1.0), [])
        self.assertEqual(self.storage.select_session(self.pool, 0, now=1.0), [])
        self.assertEqual(len(self.storage.select_session(self.pool, 3, now=1.0)), 3)
        self.assertEqual(len(self.storage.select_session(self.pool, 50, now=1.0)), 50)
        self.assertEqual(len(self.storage.select_session(self.pool, 500, now=1.0)), 252)

    def test_stats_track_accuracy_mastery_and_due_counts(self) -> None:
        now = 500_000.0
        for index in range(4):
            self.storage.record_answer("library", True, now=now - 10 + index)
        # library: box 4, mastered; next due far in the future.
        self.storage.record_answer("recipe", False, now=now - 5)  # box 0, future due
        self.storage.record_answer("weather", True, now=now - 5)  # box 1, future due
        stats = self.storage.stats(self.pool, now=now)
        self.assertEqual(stats["attempts"], 6)
        self.assertEqual(stats["correct"], 5)
        self.assertAlmostEqual(stats["accuracy"], 5 / 6)
        self.assertEqual(stats["seen_count"], 3)
        self.assertEqual(stats["mastered"], 1)
        self.assertEqual(stats["known"], 0)
        self.assertEqual(stats["due_now"], 249)  # 249 unseen; all three seen words are future-due
        self.assertEqual(stats["by_level"]["A2"]["words"], 19)
        self.assertEqual(stats["by_level"]["A2"]["attempts"], 6)
        self.assertEqual(stats["by_level"]["A2"]["seen"], 3)
        self.assertEqual(stats["by_level"]["B1"]["attempts"], 0)
        self.assertEqual(stats["by_level"]["B1"]["accuracy"], 0.0)

    def test_due_word_is_selected_again_after_interval(self) -> None:
        now = 900_000.0
        progress = self.storage.record_answer("library", False, now=now)
        # One second early: the failed word is not due yet, so an unseen word
        # (recipe, the next in pool order) is selected first.
        self.assertEqual(
            self.storage.select_session(self.pool, 1, now=progress.due_at - 1)[0].key,
            "recipe",
        )
        chosen = self.storage.select_session(self.pool, 500, now=progress.due_at + 1)
        self.assertIn("library", [entry.key for entry in chosen])
        self.assertEqual(chosen[0].key, "library")

    def test_mark_known_excludes_word_and_unmark_returns_to_queue(self) -> None:
        now = self.now
        self.storage.record_answer("library", True, now=now - 100)
        known = self.storage.mark_known("library", now=now)
        self.assertTrue(known.known)
        self.assertEqual(known.box, 4)
        self.assertEqual(known.known_at, now)
        self.assertEqual(known.due_at, now + KNOWN_INTERVAL_SECONDS)
        self.assertAlmostEqual(known.ease, 1.3)
        self.assertEqual(known.times_seen, 1)
        self.assertEqual(known.times_correct, 1)

        session = self.storage.select_session(self.pool, 500, force=True, now=now + 10)
        self.assertNotIn("library", [entry.key for entry in session])
        stats = self.storage.stats(self.pool, now=now + 10)
        self.assertEqual(stats["known"], 1)
        self.assertEqual(stats["due_now"], 251)
        self.assertEqual(stats["mastered"], 1)
        self.assertEqual(
            [event["kind"] for event in self.storage.events_for("library")],
            ["answer", "known"],
        )

        restored = self.storage.unmark_known("library", now=now + 100)
        self.assertIsNotNone(restored)
        assert restored is not None
        self.assertFalse(restored.known)
        self.assertIsNone(restored.known_at)
        self.assertEqual(restored.box, 1)
        self.assertEqual(restored.ease, 1.0)
        self.assertEqual(restored.due_at, now + 100)
        self.assertEqual(restored.times_seen, 1)
        selected = self.storage.select_session(self.pool, 500, now=now + 101)
        self.assertEqual(selected[0].key, "library")
        self.assertEqual(self.storage.events_for("library")[-1]["kind"], "unmark")
        self.assertIsNone(self.storage.unmark_known("not-a-real-word", now=now))

    def test_mark_known_from_unseen_and_answer_turns_it_back_to_learning(self) -> None:
        known = self.storage.mark_known("journey", now=self.now)
        self.assertEqual(known.times_seen, 0)
        self.assertTrue(known.known)
        answered = self.storage.record_answer("journey", True, now=self.now + 200)
        self.assertFalse(answered.known)
        self.assertEqual(answered.box, 1)
        self.assertEqual(answered.times_seen, 1)
        self.assertEqual(answered.times_correct, 1)
        self.assertEqual(
            [event["kind"] for event in self.storage.events_for("journey")],
            ["known", "answer"],
        )

    def test_memory_curve_matches_due_time_and_target_retention(self) -> None:
        now = 2_000_000.0
        progress = self.storage.record_answer("library", True, now=now)
        expected_half_life = (progress.due_at - now) / 86400.0 / math.log2(
            1.0 / MEMORY_TARGET_RETENTION
        )
        self.assertAlmostEqual(half_life_days(progress), expected_half_life, places=6)
        self.assertAlmostEqual(retention_at(progress, now), 1.0, places=6)
        self.assertAlmostEqual(retention_at(progress, progress.due_at), 0.75, places=5)
        self.assertAlmostEqual(
            retention_at(progress, now + half_life_days(progress) * 86400.0),
            0.5,
            places=6,
        )
        self.assertAlmostEqual(retention_at(progress, now - 5000.0), 1.0, places=6)

        curve = memory_curve(progress, now, past_days=0.0, future_days=14.0, samples=50)
        self.assertIsNotNone(curve)
        assert curve is not None
        self.assertEqual(len(curve["points"]), 51)
        self.assertAlmostEqual(curve["current_retention"], 1.0, places=6)
        self.assertAlmostEqual(curve["due_in_days"], 1.1, places=6)
        self.assertEqual(curve["target_retention"], MEMORY_TARGET_RETENTION)
        self.assertAlmostEqual(curve["points"][0][0], 0.0, places=6)
        self.assertAlmostEqual(curve["points"][-1][0], 14.0, places=6)
        self.assertGreater(curve["points"][-1][1], 0.0)
        self.assertLess(curve["points"][-1][1], curve["points"][0][1])

        known = self.storage.mark_known("recipe", now=now)
        known_curve = memory_curve(known, now, past_days=0.0, future_days=30.0)
        self.assertIsNotNone(known_curve)
        assert known_curve is not None
        self.assertAlmostEqual(known_curve["due_in_days"], 30.0, places=6)
        self.assertAlmostEqual(known_curve["current_retention"], 1.0, places=6)
        self.assertAlmostEqual(retention_at(known, known.due_at), 0.75, places=5)
        self.assertIsNone(memory_curve(None, now))

    def test_memory_snapshot_and_forecast(self) -> None:
        now = 3_000_000.0
        library = self.storage.record_answer("library", False, now=now - 200)  # due soon
        recipe = self.storage.record_answer("recipe", True, now=now - 5)  # tomorrow
        weather = self.storage.record_answer("weather", True, now=now - 90000)  # due soon
        self.storage.mark_known("journey", now=now)
        snapshot = self.storage.memory_snapshot(self.pool, now=now, days=7)
        self.assertEqual(snapshot["learning_count"], 3)
        self.assertEqual(snapshot["known_count"], 1)
        self.assertEqual(snapshot["unseen_count"], 248)
        self.assertEqual(snapshot["review_due"], 0)
        self.assertEqual(snapshot["at_risk"], 0)
        expected_average = sum(
            retention_at(item, now) for item in (library, recipe, weather)
        ) / 3.0
        self.assertAlmostEqual(snapshot["avg_retention"], expected_average, places=6)
        forecast = snapshot["forecast"]
        self.assertEqual(len(forecast), 7)
        self.assertEqual(forecast[0]["label"], "今天")
        self.assertEqual(forecast[1]["label"], "明天")
        self.assertEqual(forecast[0]["count"], 2)
        self.assertEqual(forecast[1]["count"], 1)
        self.assertEqual(snapshot["future_days_total"], 3)
        self.assertEqual(sum(item["count"] for item in forecast), 3)

    def test_memory_snapshot_marks_low_retention_words_at_risk(self) -> None:
        now = 4_000_000.0
        progress = self.storage.record_answer("library", True, now=now)
        later = progress.last_seen + half_life_days(progress) * 86400.0 * 1.2  # R < 0.5
        snapshot = self.storage.memory_snapshot(self.pool, now=later, days=7)
        self.assertEqual(snapshot["at_risk"], 1)
        self.assertEqual(snapshot["review_due"], 1)
        self.assertGreater(snapshot["future_days_total"], 0)

    def test_reset_clears_progress_events_and_persists(self) -> None:
        self.storage.record_answer("library", True, now=1.0)
        self.assertTrue(self.db_path.exists())
        self.assertTrue(self.storage.events_for("library"))
        self.storage.reset_progress()
        self.assertEqual(self.storage.all_progress(), {})
        self.assertEqual(self.storage.events_for("library"), [])
        self.assertEqual(self.storage.stats(self.pool)["attempts"], 0)
        self.storage.record_answer("recipe", True, now=2.0)
        self.storage.close()
        reopened = Storage(self.db_path)
        try:
            self.assertIsNone(reopened.get_progress("library"))
            self.assertEqual(reopened.get_progress("recipe").box, 1)
            self.storage = reopened
        finally:
            # tearDown closes self.storage; avoid closing twice by rebinding
            # it to the reopened instance (which is still open here).
            self.storage = reopened

    def test_legacy_v010_database_is_migrated_in_place(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy.db"
            connection = sqlite3.connect(str(path))
            connection.execute(
                "CREATE TABLE progress (word TEXT PRIMARY KEY, box INTEGER NOT NULL DEFAULT 0, "
                "times_seen INTEGER NOT NULL DEFAULT 0, times_correct INTEGER NOT NULL DEFAULT 0, "
                "last_seen REAL NOT NULL, due_at REAL NOT NULL)"
            )
            connection.execute(
                "INSERT INTO progress VALUES ('library', 2, 3, 2, 1000.0, 5000.0)"
            )
            connection.commit()
            connection.close()
            legacy = Storage(path)
            try:
                migrated = legacy.get_progress("library")
                self.assertIsNotNone(migrated)
                assert migrated is not None
                self.assertEqual(migrated.box, 2)
                self.assertEqual(migrated.times_seen, 3)
                self.assertEqual(migrated.times_correct, 2)
                self.assertFalse(migrated.known)
                self.assertIsNone(migrated.known_at)
                self.assertEqual(migrated.ease, 1.0)
                self.assertEqual(migrated.lapses, 0)
                columns = {
                    row[1] for row in legacy.connection.execute("PRAGMA table_info(progress)")
                }
                self.assertTrue({"known", "known_at", "ease", "lapses"} <= columns)
                tables = {
                    row[0]
                    for row in legacy.connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    )
                }
                self.assertIn("review_events", tables)
                self.assertEqual(legacy.events_for("library"), [])
                updated = legacy.record_answer("library", True, now=10_000.0)
                self.assertEqual(updated.times_seen, 4)
                self.assertEqual(updated.box, 3)
                self.assertEqual(len(legacy.events_for("library")), 1)
            finally:
                legacy.close()

    def test_review_labels_cover_all_boxes(self) -> None:
        self.assertIn("10", review_label(0))
        self.assertEqual(review_label(1), "明天")
        self.assertEqual(review_label(2), "3 天后")
        self.assertEqual(review_label(3), "7 天后")
        self.assertEqual(review_label(4), "14 天后")
        self.assertEqual(review_label(99), "14 天后")
        self.assertEqual(MASTERED_BOX, 3)


if __name__ == "__main__":
    unittest.main()
