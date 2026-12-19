"""Tests for the command line interface."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from repoready.cli import main
from support import make_repo


def run_cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_json_scan_exits_zero_and_parses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            code, out, _ = run_cli("scan", str(root), "--format", "json")
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["tool"], "repoready")
        self.assertEqual(payload["result"], "pass")
        self.assertGreater(payload["summary"]["pass"], 0)

    def test_failure_exits_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), extra={".env": "SECRET=1\n"}, force=(".env",))
            code, out, _ = run_cli("scan", str(root))
        self.assertEqual(code, 1)
        self.assertIn("FAIL", out)

    def test_strict_turns_warnings_into_exit_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp), remove=("LICENSE",))
            lenient, _, _ = run_cli("scan", str(root))
            strict, _, _ = run_cli("scan", str(root), "--strict")
        self.assertEqual(lenient, 0)
        self.assertEqual(strict, 1)

    def test_output_file_is_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            target = Path(tmp) / "report.md"
            code, out, _ = run_cli("scan", str(root), "--output", str(target))
            self.assertEqual(code, 0)
            self.assertIn("wrote", out)
            self.assertIn("# RepoReady report", target.read_text(encoding="utf-8"))

    def test_missing_directory_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run_cli("scan", str(Path(tmp) / "nope"))
        self.assertEqual(code, 2)
        self.assertIn("not a directory", err)


if __name__ == "__main__":
    unittest.main()
