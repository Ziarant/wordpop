from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


class CliTests(unittest.TestCase):
    def run_cli(self, *args: str, home: str) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["WORDPOP_HOME"] = home
        env["PYTHONIOENCODING"] = "utf-8"
        return subprocess.run(
            [sys.executable, "-m", "wordpop", *args],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )

    def test_version(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            result = self.run_cli("--version", home=home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("wordpop 0.2.0", result.stdout)

    def test_stats_json_is_valid_utf8(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            result = self.run_cli("--stats", home=home)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["version"], "0.2.0")
            self.assertEqual(data["pool_size"], 252)
            self.assertEqual(data["attempts"], 0)
            self.assertEqual(data["warnings"], [])
            self.assertEqual(data["settings"]["levels"], ["A2", "B1", "B2", "C1", "C2"])
            self.assertTrue((Path(home) / "progress.db").exists())
            self.assertFalse((Path(home) / "settings.json").exists())


if __name__ == "__main__":
    unittest.main()
