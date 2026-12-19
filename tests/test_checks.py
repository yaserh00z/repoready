"""Tests for the readiness checks."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from repoready.checks import FAIL, PASS, WARN, check_readme, run_checks
from support import make_repo, statuses

AWS_KEY = "AKIA" + "A1B2C3D4E5F6G7H8"  # split so this repository's own scan stays clean


class CleanRepoTests(unittest.TestCase):
    def test_clean_repo_has_no_warnings_or_failures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            findings = run_checks(root)
        self.assertEqual([f for f in findings if f.status != PASS], [])

    def test_non_git_directory_skips_tracked_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "README.md").write_text("# x\n" + "word " * 100, encoding="utf-8")
            findings = run_checks(Path(tmp))
        result = statuses(findings)
        self.assertEqual(result["git"], WARN)
        self.assertNotIn("secrets", result)


class BasicFileTests(unittest.TestCase):
    def test_missing_readme_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), remove=("README.md",))
            findings = run_checks(root)
        self.assertEqual(statuses(findings)["readme"], FAIL)

    def test_short_readme_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), extra={"README.md": "# hi\n"})
            findings = run_checks(root)
        self.assertEqual(statuses(findings)["readme"], WARN)

    def test_missing_license_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), remove=("LICENSE",))
            findings = run_checks(root)
        self.assertEqual(statuses(findings)["license"], WARN)

    def test_missing_manifest_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), remove=("pyproject.toml",))
            findings = run_checks(root)
        self.assertEqual(statuses(findings)["manifest"], WARN)

    def test_missing_tests_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), remove=("tests/test_demo.py",))
            findings = run_checks(root)
        self.assertEqual(statuses(findings)["tests"], WARN)

    def test_missing_ci_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), remove=(".github/workflows/ci.yml",))
            findings = run_checks(root)
        self.assertEqual(statuses(findings)["ci"], WARN)

    def test_gitignore_without_entries_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), extra={".gitignore": "*.log\n"})
            findings = run_checks(root)
        self.assertEqual(statuses(findings)["gitignore"], WARN)


class RiskTests(unittest.TestCase):
    def test_tracked_env_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), extra={".env": "DATABASE_URL=postgres://x\n"}, force=(".env",))
            findings = run_checks(root)
        self.assertEqual(statuses(findings)["env-tracked"], FAIL)

    def test_secret_is_reported_but_its_value_is_hidden(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), extra={"config.py": f'AWS_KEY = "{AWS_KEY}"\n'})
            findings = run_checks(root)
        secret = next(f for f in findings if f.check == "secrets")
        self.assertEqual(secret.status, FAIL)
        self.assertIn("AWS access key", secret.detail)
        self.assertNotIn(AWS_KEY, secret.detail)
        self.assertIn("config.py", secret.detail)

    def test_large_tracked_file_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), extra={"data/blob.bin": b"x" * (1024 * 1024 + 100)})
            findings = run_checks(root, max_file_mb=1.0)
        self.assertEqual(statuses(findings)["large-files"], WARN)

    def test_conflict_markers_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), extra={"notes.md": "<<<<<<< HEAD\na\n=======\nb\n>>>>>>> branch\n"})
            findings = run_checks(root)
        self.assertEqual(statuses(findings)["conflict-markers"], FAIL)

    def test_markers_mentioned_in_prose_are_not_conflicts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), extra={
                "docs.md": "Git writes <<<<<<< and >>>>>>> around a ======= line.\n",
            })
            findings = run_checks(root)
        self.assertEqual(statuses(findings)["conflict-markers"], PASS)


class ReadmeCheckTests(unittest.TestCase):
    def test_readme_is_found_case_insensitively(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README").write_text("x" * 400, encoding="utf-8")
            self.assertEqual(check_readme(root).status, PASS)


if __name__ == "__main__":
    unittest.main()
