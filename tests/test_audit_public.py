from __future__ import annotations

import unittest

from scripts.audit_public import email_is_allowed, is_forbidden_path, scan_text


class AuditPublicTests(unittest.TestCase):
    def test_clean_code_and_placeholder_text_pass(self) -> None:
        text = "\n".join(
            [
                "API endpoint: https://api.github.com/user",
                "Contact: maintainer@example.com",
                "Data directory: %APPDATA%\\WordPop",
                "Loopback: http://127.0.0.1:8080/health",
                "Short prefix in docs: ghp_ is a token prefix, not a token.",
            ]
        )
        self.assertEqual(scan_text(text), [])

    def test_detects_github_token_without_literal_in_source(self) -> None:
        fake = "ghp_" + "A1b2C3d4E5" * 4
        self.assertTrue(any("GitHub" in label for _, label in scan_text("token = '" + fake + "'")))
        fake_pat = "github_pat_" + "A1b2C3d4E5_" * 3
        self.assertTrue(any("GitHub" in label for _, label in scan_text(fake_pat)))

    def test_detects_other_secret_shapes(self) -> None:
        samples = [
            "AKIA" + "ABCDEFGHIJKLMNOP",
            "-----BEGIN " + "PRIVATE KEY-----",
            "sk-" + "a" * 32,
            "xoxb-" + "1234567890-abcdef",
            "AIza" + "a" * 35,
            "Authorization: Bearer " + "z" * 32,
            "https://" + "user" + ":" + "pass" + "@" + "example.org/path",
        ]
        for sample in samples:
            with self.subTest(sample_prefix=sample[:12]):
                self.assertTrue(scan_text(sample), sample[:12])

    def test_email_allowlist_and_personal_email(self) -> None:
        self.assertTrue(email_is_allowed("maintainer" + "@" + "example.com"))
        self.assertTrue(email_is_allowed("someone" + "@" + "users.noreply.github.com"))
        self.assertFalse(email_is_allowed("real.person" + "@" + "mailbox.example"))
        personal = "real.person" + "@" + "mailbox" + "." + "com"
        findings = scan_text("mail: " + personal)
        self.assertEqual(findings, [(1, "邮箱地址")])

    def test_detects_user_paths_and_private_ip(self) -> None:
        win_path = "D:" + "\\Users\\" + "Alice\\secret.txt"
        self.assertTrue(any("Windows 用户目录" in label for _, label in scan_text(win_path)))
        posix_path = "/" + "home/" + "alice/project"
        self.assertTrue(any("POSIX 用户目录" in label for _, label in scan_text(posix_path)))
        private_ip = "192." + "168.1.20"
        self.assertTrue(any("私有网段" in label for _, label in scan_text(private_ip)))

    def test_dynamic_sensitive_terms_are_labeled_not_printed(self) -> None:
        findings = scan_text("internal codename: bluebird", ["bluebird"])
        self.assertEqual(findings, [(1, "本地敏感词 #1")])

    def test_forbidden_paths(self) -> None:
        for path in (
            ".env",
            ".env.local",
            ".sanitize-denylist",
            "settings.json",
            "data/progress.db",
            "certs/server.pem",
            "stray.sqlite3",
            "old/settings.json",
        ):
            with self.subTest(path=path):
                self.assertTrue(is_forbidden_path(path))
        for path in (
            ".env.example",
            "docs/settings.json.md",
            "wordpop/config.py",
            "assets/wordpop.png",
            ".gitignore",
        ):
            with self.subTest(path=path):
                self.assertFalse(is_forbidden_path(path), path)


if __name__ == "__main__":
    unittest.main()
