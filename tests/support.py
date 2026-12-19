"""Shared helpers for the RepoReady tests."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

GIT = shutil.which("git")

LONG_README = "# Demo project\n\n" + (
    "This demo project explains what it does, how to install it and how to run it. "
) * 10

BASE_FILES: dict[str, str | bytes] = {
    "README.md": LONG_README,
    "LICENSE": "MIT License\n",
    "pyproject.toml": "[project]\nname = 'demo'\n",
    "tests/test_demo.py": "def test_ok():\n    assert True\n",
    ".github/workflows/ci.yml": "name: ci\non: push\n",
    ".gitignore": "__pycache__/\n.venv/\n.env\n",
}


def make_repo(
    root: Path,
    extra: dict[str, str | bytes] | None = None,
    remove: tuple[str, ...] = (),
    force: tuple[str, ...] = (),
) -> Path:
    """Write BASE_FILES plus extra, then git init and stage everything."""
    files = dict(BASE_FILES)
    if extra:
        files.update(extra)
    for name in remove:
        files.pop(name, None)
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
    subprocess.run([GIT or "git", "init", "-q", str(root)], check=True)
    subprocess.run([GIT or "git", "-C", str(root), "add", "-A"], check=True)
    if force:
        subprocess.run([GIT or "git", "-C", str(root), "add", "-f", *force], check=True)
    return root


def statuses(findings) -> dict[str, str]:
    return {finding.check: finding.status for finding in findings}
