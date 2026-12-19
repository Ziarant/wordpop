from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from wordpop.config import Settings, default_settings, load_settings, save_settings
from wordpop.models import BUILTIN_PACK_IDS, TARGET_LEVELS


class SettingsTests(unittest.TestCase):
    def test_defaults_are_valid(self) -> None:
        settings = default_settings()
        self.assertEqual(settings.validate(), [])
        self.assertEqual(settings.levels, list(TARGET_LEVELS))
        self.assertEqual(settings.enabled_packs, list(BUILTIN_PACK_IDS))
        self.assertEqual(len(settings.enabled_packs), 10)
        self.assertEqual(settings.session_size, 5)

    def test_validation_reports_bad_values(self) -> None:
        settings = Settings(
            levels=[],
            session_size=2,
            interval_minutes=0,
            snooze_minutes=121,
            popup_position="moon",
            custom_packs=[{"id": "x", "name": "x", "file": "../secret.json"}],
            schema_version=99,
        )
        errors = settings.validate()
        self.assertGreaterEqual(len(errors), 6)
        joined = "\n".join(errors)
        for fragment in ("难度", "题数", "提醒间隔", "稍后提醒", "popup_position", "file", "配置版本"):
            self.assertIn(fragment, joined)

    def test_booleans_must_be_real_booleans(self) -> None:
        settings = Settings()
        settings.reminders_enabled = "yes"  # type: ignore[assignment]
        self.assertTrue(any("reminders_enabled" in error for error in settings.validate()))

    def test_roundtrip_with_isolated_home(self) -> None:
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"WORDPOP_HOME": home}):
            settings = Settings(
                enabled_packs=["core", "custom-sample"],
                custom_packs=[{"id": "custom-sample", "name": "示例", "file": "custom-sample.json"}],
                levels=["B1", "B2"],
                session_size=7,
                interval_minutes=45,
                snooze_minutes=12,
                reminders_enabled=False,
                always_on_top=False,
                popup_position="center",
                sound_enabled=False,
                launch_at_login=True,
            )
            save_settings(settings)
            again = load_settings()
            self.assertEqual(again, settings)
            raw = json.loads((Path(home) / "settings.json").read_text(encoding="utf-8"))
            self.assertEqual(raw["levels"], ["B1", "B2"])
            self.assertEqual(raw["popup_position"], "center")

    def test_invalid_file_falls_back_to_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"WORDPOP_HOME": home}):
            path = Path(home) / "settings.json"
            path.write_text("{ not valid json", encoding="utf-8")
            self.assertEqual(load_settings(), default_settings())
            path.write_text(json.dumps({"session_size": 99}), encoding="utf-8")
            self.assertEqual(load_settings(), default_settings())

    def test_from_dict_sorts_and_deduplicates_levels(self) -> None:
        settings = Settings.from_dict({"levels": ["C1", "A2", "B1", "A2"], "session_size": 5.0})
        self.assertEqual(settings.levels, ["A2", "B1", "C1"])
        self.assertIsInstance(settings.session_size, int)

    def test_save_rejects_invalid_settings(self) -> None:
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"WORDPOP_HOME": home}):
            with self.assertRaises(ValueError):
                save_settings(Settings(session_size=100))
            self.assertFalse((Path(home) / "settings.json").exists())


if __name__ == "__main__":
    unittest.main()
