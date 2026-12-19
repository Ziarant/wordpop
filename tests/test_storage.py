from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from wordpop.packs import load_builtin_packs
from wordpop.quiz import build_pool
from wordpop.storage import (
    BOX_INTERVALS_SECONDS,
    MASTERED_BOX,
    Storage,
    review_label,
)


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "progress.db"
        self.storage = Storage(self.db_path)
        packs = load_builtin_packs()
        self.pool = build_pool(packs, ["A2", "B1", "B2", "C1", "C2"])

    def tearDown(self) -> None:
        self.storage.close()
        self.temp.cleanup()

    def test_database_is_created_and_empty_stats(self) -> None:
        self.assertTrue(self.db_path.exists())
        stats = self.storage.stats(self.pool, now=1000.0)
        self.assertEqual(stats["pool_size"], 112)
        self.assertEqual(stats["attempts"], 0)
        self.assertEqual(stats["accuracy"], 0.0)
        self.assertEqual(stats["mastered"], 0)
        self.assertEqual(stats["due_now"], 112)
        self.assertEqual(stats["by_level"]["B2"]["words"], 31)
        self.assertEqual(sum(bucket["words"] for bucket in stats["by_level"].values()), 112)

    def test_first_correct_moves_to_box_one_and_first_wrong_to_box_zero(self) -> None:
        now = 10_000.0
        correct = self.storage.record_answer("library", True, now=now)
        self.assertEqual(correct.box, 1)
        self.assertEqual(correct.times_seen, 1)
        self.assertEqual(correct.times_correct, 1)
        self.assertEqual(correct.due_at, now + BOX_INTERVALS_SECONDS[1])
        wrong = self.storage.record_answer("recipe", False, now=now)
        self.assertEqual(wrong.box, 0)
        self.assertEqual(wrong.times_seen, 1)
        self.assertEqual(wrong.times_correct, 0)
        self.assertEqual(wrong.due_at, now + BOX_INTERVALS_SECONDS[0])

    def test_box_progression_caps_and_wrong_resets(self) -> None:
        now = 50_000.0
        for step in range(6):
            progress = self.storage.record_answer("library", True, now=now + step)
            self.assertEqual(progress.box, min(step + 1, 4))
        self.assertEqual(progress.box, 4)
        self.assertEqual(progress.times_seen, 6)
        self.assertEqual(progress.times_correct, 6)
        reset = self.storage.record_answer("library", False, now=now + 10)
        self.assertEqual(reset.box, 0)
        self.assertEqual(reset.times_seen, 7)
        self.assertEqual(reset.times_correct, 6)
        self.assertEqual(reset.due_at, now + 10 + BOX_INTERVALS_SECONDS[0])

    def test_select_session_prefers_due_reviews_then_new_words(self) -> None:
        now = 100_000.0
        self.storage.record_answer("library", True, now=now - 500)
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
        # All three now have different future due times.
        session = self.storage.select_session(self.pool, 4, force=True, now=now)
        expected_order = ["recipe", "weather", "library"]
        due_map = {key: self.storage.get_progress(key).due_at for key in expected_order}
        expected_order.sort(key=lambda key: due_map[key])
        self.assertEqual([e.key for e in session[:3]], expected_order)
        self.assertEqual(len(session), 4)

    def test_select_session_respects_limit_and_empty_pool(self) -> None:
        self.assertEqual(self.storage.select_session([], 5, now=1.0), [])
        self.assertEqual(self.storage.select_session(self.pool, 0, now=1.0), [])
        self.assertEqual(len(self.storage.select_session(self.pool, 3, now=1.0)), 3)
        self.assertEqual(len(self.storage.select_session(self.pool, 50, now=1.0)), 50)
        self.assertEqual(len(self.storage.select_session(self.pool, 500, now=1.0)), 112)

    def test_stats_track_accuracy_mastery_and_due_counts(self) -> None:
        now = 500_000.0
        for index in range(4):
            self.storage.record_answer("library", True, now=now - 10 + index)
        # library: box 4, mastered; next due far in the future.
        self.storage.record_answer("recipe", False, now=now - 5)  # box 0, due in 10 min
        self.storage.record_answer("weather", True, now=now - 5)  # box 1, due tomorrow
        stats = self.storage.stats(self.pool, now=now)
        self.assertEqual(stats["attempts"], 6)
        self.assertEqual(stats["correct"], 5)
        self.assertAlmostEqual(stats["accuracy"], 5 / 6)
        self.assertEqual(stats["seen_count"], 3)
        self.assertEqual(stats["mastered"], 1)
        self.assertEqual(stats["due_now"], 109)  # 109 unseen; all three seen words are future-due
        self.assertEqual(stats["by_level"]["A2"]["words"], 19)
        self.assertEqual(stats["by_level"]["A2"]["attempts"], 6)
        self.assertEqual(stats["by_level"]["A2"]["seen"], 3)
        self.assertEqual(stats["by_level"]["B1"]["attempts"], 0)
        self.assertEqual(stats["by_level"]["B1"]["accuracy"], 0.0)

    def test_due_word_is_selected_again_after_interval(self) -> None:
        now = 900_000.0
        self.storage.record_answer("library", False, now=now)
        # One second early: the failed word is not due yet, so an unseen word
        # (recipe, the next in pool order) is selected first.
        self.assertEqual(self.storage.select_session(self.pool, 1, now=now + 599)[0].key, "recipe")
        chosen = self.storage.select_session(self.pool, 112, now=now + 601)
        self.assertIn("library", [entry.key for entry in chosen])
        self.assertEqual(chosen[0].key, "library")

    def test_reset_only_clears_progress_and_persists(self) -> None:
        self.storage.record_answer("library", True, now=1.0)
        self.assertTrue(self.db_path.exists())
        self.storage.reset_progress()
        self.assertEqual(self.storage.all_progress(), {})
        self.assertEqual(self.storage.stats(self.pool)["attempts"], 0)
        self.storage.record_answer("recipe", True, now=2.0)
        self.storage.close()
        reopened = Storage(self.db_path)
        try:
            self.assertIsNone(reopened.get_progress("library"))
            self.assertEqual(reopened.get_progress("recipe").box, 1)
        finally:
            reopened.close()
            self.storage = Storage(self.db_path)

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
