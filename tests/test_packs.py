from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from wordpop.config import Settings
from wordpop.models import CEFR_ORDER, PackValidationError, build_word_entry
from wordpop.packs import (
    builtin_packs_dir,
    delete_custom_pack_file,
    load_all_packs,
    load_builtin_packs,
    pack_ref,
    read_custom_pack,
    save_custom_pack,
)
from wordpop.paths import custom_packs_dir


ROOT = Path(__file__).resolve().parent.parent
VALID_ENTRY = {
    "word": "wander",
    "pos": "verb",
    "level": "B2",
    "gloss": "walk slowly around a place without a clear purpose",
    "gloss_level": "B1",
    "meaning_zh": "漫步；闲逛",
    "example": "We wandered around the old town all afternoon.",
    "topic": "movement",
}


class BuiltinPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.packs = load_builtin_packs()
        cls.entries = [entry for pack in cls.packs for entry in pack.words]

    def test_builtin_packs(self) -> None:
        self.assertEqual(
            [pack.id for pack in self.packs],
            [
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
            ],
        )
        self.assertEqual([len(pack.words) for pack in self.packs], [40, 36, 36] + [20] * 7)
        self.assertEqual(len(self.entries), 252)
        self.assertTrue(all(pack.builtin for pack in self.packs))
        self.assertEqual(
            [p.name for p in self.packs],
            [
                "核心高频",
                "校园进阶",
                "高阶表达",
                "四级核心 CET-4",
                "六级进阶 CET-6",
                "考研英语",
                "商务职场",
                "科技互联网",
                "医疗健康",
                "环境与能源",
            ],
        )
        self.assertEqual(
            [p.category for p in self.packs],
            ["general"] * 3 + ["exam"] * 3 + ["domain"] * 4,
        )
        self.assertEqual(self.packs[0].level_counts(), {"A2": 19, "B1": 21})
        self.assertEqual(self.packs[1].level_counts(), {"B1": 14, "B2": 22})
        self.assertEqual(self.packs[2].level_counts(), {"B2": 9, "C1": 21, "C2": 6})
        self.assertEqual(self.packs[3].level_counts(), {"B1": 12, "B2": 8})
        self.assertEqual(self.packs[4].level_counts(), {"B2": 8, "C1": 12})
        self.assertEqual(self.packs[5].level_counts(), {"B2": 5, "C1": 11, "C2": 4})
        self.assertEqual(self.packs[6].level_counts(), {"B1": 4, "B2": 10, "C1": 6})
        self.assertEqual(self.packs[7].level_counts(), {"B2": 10, "C1": 10})
        self.assertEqual(self.packs[8].level_counts(), {"B1": 4, "B2": 7, "C1": 9})
        self.assertEqual(self.packs[9].level_counts(), {"B2": 8, "C1": 12})

    def test_every_gloss_is_at_least_one_level_lower(self) -> None:
        for entry in self.entries:
            with self.subTest(word=entry.word):
                self.assertLess(CEFR_ORDER[entry.gloss_level], CEFR_ORDER[entry.level])
                self.assertGreaterEqual(CEFR_ORDER[entry.level], CEFR_ORDER["A2"])

    def test_entries_are_complete_and_unique(self) -> None:
        self.assertEqual(len({entry.key for entry in self.entries}), 252)
        self.assertEqual(len({entry.gloss.lower() for entry in self.entries}), 252)
        for entry in self.entries:
            with self.subTest(word=entry.word):
                self.assertTrue(entry.word.isascii())
                self.assertTrue(entry.gloss.isascii())
                self.assertTrue(entry.meaning_zh)
                self.assertTrue(entry.example)
                self.assertTrue(entry.topic)
                self.assertFalse(any("\u4e00" <= ch <= "\u9fff" for ch in entry.gloss))
                self.assertIn(entry.pos, {"noun", "verb", "adjective", "adverb"})

    def test_each_pack_supports_quality_distractors_for_every_part_of_speech(self) -> None:
        for pack in self.packs:
            for pos in ("noun", "verb", "adjective", "adverb"):
                with self.subTest(pack=pack.id, pos=pos):
                    same_pos = [entry for entry in pack.words if entry.pos == pos]
                    self.assertGreaterEqual(len(same_pos), 4)
                    self.assertGreaterEqual(len({entry.topic for entry in same_pos}), 4)


class ImportTests(unittest.TestCase):
    def test_import_example_json(self) -> None:
        pack = read_custom_pack(ROOT / "examples" / "custom-pack.json")
        self.assertEqual(pack.name, "旅行补充词")
        self.assertEqual(len(pack.words), 5)
        self.assertFalse(pack.builtin)
        self.assertEqual(pack.category, "custom")
        self.assertTrue(pack.id.startswith("custom-"))
        self.assertEqual(len(pack.id), 7 + len("pack") + 1 + 8)  # slug fallback + hash
        self.assertEqual(read_custom_pack(ROOT / "examples" / "custom-pack.json").id, pack.id)

    def test_import_example_csv_with_bom(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "study-pack.csv"
            text = (ROOT / "examples" / "custom-pack.csv").read_text(encoding="utf-8")
            path.write_text("\ufeff" + text, encoding="utf-8")
            pack = read_custom_pack(path)
        self.assertEqual(pack.name, "study-pack")
        self.assertEqual(len(pack.words), 5)
        self.assertEqual(pack.words[0].word, "revise")
        self.assertEqual(pack.words[0].pos, "verb")
        self.assertEqual(pack.words[0].meaning_zh, "复习；修订")
        self.assertIn("study", {entry.topic for entry in pack.words})

    def test_csv_missing_required_column(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.csv"
            path.write_text("word,pos,level\nwander,verb,B2\n", encoding="utf-8")
            with self.assertRaises(PackValidationError) as ctx:
                read_custom_pack(path)
            self.assertIn("缺少列", str(ctx.exception))

    def test_unsupported_extension(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "words.txt"
            path.write_text("wander,verb,B2", encoding="utf-8")
            with self.assertRaises(PackValidationError):
                read_custom_pack(path)

    def test_invalid_json_error_is_readable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.json"
            path.write_text('{"words": [}', encoding="utf-8")
            with self.assertRaises(PackValidationError) as ctx:
                read_custom_pack(path)
            self.assertIn("无法读取 JSON", str(ctx.exception))

    def test_entry_level_rule(self) -> None:
        good = build_word_entry(VALID_ENTRY, "custom-x", "测试", 1)
        self.assertEqual(good.level, "B2")
        cases = [
            ({"gloss_level": "B2"}, "至少低一级"),
            ({"gloss_level": "C1"}, "至少低一级"),
            ({"level": "A1", "gloss_level": "A1"}, "目标词不能是 A1"),
            ({"gloss": "walk around slowly / 漫步"}, "不能包含中文"),
            ({"gloss": "tiny"}, "8–180"),
            ({"pos": "preposition"}, "noun/verb/adjective/adverb"),
            ({"level": "Z9"}, "CEFR"),
            ({"word": "123"}, "英文单词或短语"),
            ({"topic": ""}, "topic"),
        ]
        for changes, fragment in cases:
            raw = dict(VALID_ENTRY)
            raw.update(changes)
            with self.subTest(changes=changes):
                with self.assertRaises(PackValidationError) as ctx:
                    build_word_entry(raw, "custom-x", "测试", 1)
                self.assertIn(fragment, str(ctx.exception))
                self.assertIn("第 1 条", str(ctx.exception))

    def test_pack_level_rejections_and_duplicates(self) -> None:
        base = json.loads((ROOT / "examples" / "custom-pack.json").read_text(encoding="utf-8"))
        bad_variants = []
        duplicate = json.loads(json.dumps(base))
        duplicate["words"][1]["word"] = duplicate["words"][0]["word"]
        bad_variants.append(("duplicate", duplicate, "重复"))
        empty = json.loads(json.dumps(base))
        empty["words"] = []
        bad_variants.append(("empty", empty, "非空"))
        schema = json.loads(json.dumps(base))
        schema["schema_version"] = 9
        bad_variants.append(("schema", schema, "schema_version"))
        bad_zh = json.loads(json.dumps(base))
        bad_zh["words"][0]["gloss"] = "每天上下班；通勤"
        bad_variants.append(("chinese-gloss", bad_zh, "英文释义"))
        with tempfile.TemporaryDirectory() as tmp:
            for name, raw, fragment in bad_variants:
                with self.subTest(case=name):
                    path = Path(tmp) / f"{name}.json"
                    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
                    with self.assertRaises(PackValidationError) as ctx:
                        read_custom_pack(path)
                    self.assertIn(fragment, str(ctx.exception))

    def test_save_load_and_remove_custom_pack(self) -> None:
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"WORDPOP_HOME": home}):
            pack = read_custom_pack(ROOT / "examples" / "custom-pack.json")
            saved = save_custom_pack(pack)
            self.assertEqual(saved.parent, custom_packs_dir())
            self.assertTrue(saved.exists())
            settings = Settings(
                enabled_packs=["core", pack.id],
                custom_packs=[pack_ref(pack)],
            )
            packs, warnings = load_all_packs(settings)
            self.assertEqual(warnings, [])
            self.assertEqual(packs[-1].id, pack.id)
            self.assertEqual(packs[-1].name, "旅行补充词")
            self.assertEqual(len(packs[-1].words), 5)
            self.assertEqual(packs[-1].category, "custom")
            self.assertTrue(delete_custom_pack_file(saved.name))
            self.assertFalse(saved.exists())
            packs, warnings = load_all_packs(settings)
            self.assertTrue(any("旅行补充词" in warning for warning in warnings))
            self.assertEqual(len(packs), 10)
            self.assertNotIn(pack.id, [p.id for p in packs])

    def test_delete_cannot_escape_pack_directory(self) -> None:
        with self.assertRaises(PackValidationError):
            delete_custom_pack_file("../settings.json")
        with self.assertRaises(PackValidationError):
            delete_custom_pack_file("nested/pack.json")
        self.assertFalse(delete_custom_pack_file("does-not-exist.json"))

    def test_builtin_cannot_be_written_as_custom(self) -> None:
        pack = load_builtin_packs()[0]
        with self.assertRaises(PackValidationError):
            save_custom_pack(pack)

    def test_missing_builtin_dir_is_an_error(self) -> None:
        self.assertTrue(builtin_packs_dir().is_dir())


if __name__ == "__main__":
    unittest.main()
