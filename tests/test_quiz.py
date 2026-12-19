from __future__ import annotations

import random
import unittest

from wordpop.models import CEFR_ORDER, WordEntry
from wordpop.packs import load_builtin_packs
from wordpop.quiz import QuizUnavailable, build_pool, grade, make_question


class QuizTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.packs = load_builtin_packs()
        cls.all_levels = ["A2", "B1", "B2", "C1", "C2"]
        cls.full_pool = build_pool(cls.packs, cls.all_levels)

    def test_level_filter_counts(self) -> None:
        expected = {"A2": 19, "B1": 55, "B2": 87, "C1": 81, "C2": 10}
        for level, count in expected.items():
            with self.subTest(level=level):
                self.assertEqual(len(build_pool(self.packs, [level])), count)
        self.assertEqual(len(self.full_pool), 252)
        self.assertEqual(build_pool(self.packs, []), [])

    def test_pool_deduplicates_words_across_packs(self) -> None:
        core = self.packs[0]
        duplicate_pack = type(core)(
            id="custom-dup",
            name="重复词库",
            description="",
            words=core.words[:2],
            builtin=False,
        )
        pool = build_pool([core, duplicate_pack], ["A2"])
        self.assertEqual(len(pool), len([e for e in core.words if e.level == "A2"]))
        self.assertEqual(len({e.key for e in pool}), len(pool))

    def test_every_builtin_word_gets_four_high_quality_options(self) -> None:
        glossary = {entry.gloss: entry for entry in self.full_pool}
        for entry in self.full_pool:
            for seed in range(7):
                with self.subTest(word=entry.word, seed=seed):
                    question = make_question(entry, self.full_pool, random.Random(seed))
                    self.assertEqual(len(question.options), 4)
                    self.assertEqual(len(set(question.options)), 4)
                    self.assertEqual(question.options[question.correct_index], entry.gloss)
                    self.assertEqual(question.correct_option, entry.gloss)
                    distractors = [
                        glossary[option]
                        for option in question.options
                        if option != entry.gloss
                    ]
                    self.assertEqual(len(distractors), 3)
                    for distractor in distractors:
                        self.assertNotEqual(distractor.key, entry.key)
                        self.assertEqual(distractor.pos, entry.pos)
                        self.assertNotEqual(distractor.topic, entry.topic)
                        self.assertLess(
                            CEFR_ORDER[distractor.gloss_level], CEFR_ORDER[entry.level]
                        )
                    self.assertEqual(len({d.topic for d in distractors}), 3)

    def test_same_seed_is_deterministic_and_options_vary(self) -> None:
        entry = self.full_pool[30]
        first = make_question(entry, self.full_pool, random.Random(123))
        second = make_question(entry, self.full_pool, random.Random(123))
        self.assertEqual(first.options, second.options)
        self.assertEqual(first.correct_index, second.correct_index)
        seen = {
            tuple(make_question(entry, self.full_pool, random.Random(seed)).options)
            for seed in range(25)
        }
        self.assertGreater(len(seen), 3)

    def test_each_level_alone_is_playable(self) -> None:
        for level in self.all_levels:
            pool = build_pool(self.packs, [level])
            for entry in pool:
                with self.subTest(level=level, word=entry.word):
                    question = make_question(entry, pool, random.Random(1))
                    self.assertEqual(len(question.options), 4)
                    self.assertEqual(len(set(question.options)), 4)
                    option_entries = {item.gloss: item for item in pool}
                    for option in question.options:
                        self.assertLess(
                            CEFR_ORDER[option_entries[option].gloss_level],
                            CEFR_ORDER[entry.level],
                        )

    def test_tiny_pool_falls_back_but_still_produces_four_options(self) -> None:
        entries = [
            WordEntry("alpha", "noun", "B2", "a first test word for checking", "B1", "", "", "one", "custom", "Tiny"),
            WordEntry("beta", "verb", "B2", "a second test word for checking", "B1", "", "", "one", "custom", "Tiny"),
            WordEntry("gamma", "adjective", "B2", "a third test word for checking", "B1", "", "", "one", "custom", "Tiny"),
            WordEntry("delta", "adverb", "B2", "a fourth test word for checking", "B1", "", "", "one", "custom", "Tiny"),
        ]
        question = make_question(entries[0], entries, random.Random(4))
        self.assertEqual(len(question.options), 4)
        self.assertEqual(len(set(question.options)), 4)
        self.assertEqual(question.correct_option, entries[0].gloss)
        with self.assertRaises(QuizUnavailable):
            make_question(entries[0], entries[:3], random.Random(4))

    def test_single_pack_targets_keep_quality_with_the_full_support_pool(self) -> None:
        """Selecting only CET-4 or one domain still gets high-quality distractors."""

        glossary = {entry.gloss: entry for entry in self.full_pool}
        for pack in self.packs:
            target_pool = build_pool([pack], self.all_levels)
            for entry in target_pool:
                for seed in range(3):
                    with self.subTest(pack=pack.id, word=entry.word, seed=seed):
                        question = make_question(entry, self.full_pool, random.Random(seed))
                        self.assertEqual(question.options[question.correct_index], entry.gloss)
                        distractors = [
                            glossary[option]
                            for option in question.options
                            if option != entry.gloss
                        ]
                        self.assertEqual(len(distractors), 3)
                        for distractor in distractors:
                            self.assertEqual(distractor.pos, entry.pos)
                            self.assertNotEqual(distractor.topic, entry.topic)
                            self.assertLess(
                                CEFR_ORDER[distractor.gloss_level],
                                CEFR_ORDER[entry.level],
                            )
                        self.assertEqual(len({d.topic for d in distractors}), 3)

    def test_entry_not_in_pool_is_rejected(self) -> None:
        outsider = WordEntry("outside", "noun", "B2", "a word that is not in the pool", "B1", "", "", "other", "custom", "Tiny")
        with self.assertRaises(QuizUnavailable):
            make_question(outsider, self.full_pool, random.Random(1))

    def test_grade_only_accepts_one_valid_option(self) -> None:
        question = make_question(self.full_pool[0], self.full_pool, random.Random(2))
        self.assertTrue(grade(question, question.correct_index))
        for index in range(4):
            if index != question.correct_index:
                self.assertFalse(grade(question, index))
        for bad in (-1, 4, True, "1", None):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    grade(question, bad)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
