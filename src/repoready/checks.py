"""Read-only readiness checks for a local project."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

PASS = "pass"
WARN = "warn"
FAIL = "fail"

STATUS_ORDER = {PASS: 0, WARN: 1, FAIL: 2}
STATUS_ICON = {PASS: "PASS", WARN: "WARN", FAIL: "FAIL"}

MAX_TEXT_BYTES = 1_000_000

SECRET_PATTERNS: list[tuple[str, "re.Pattern[str]"]] = []  # filled in _patterns()


def _patterns() -> list[tuple[str, "re.Pattern[str]"]]:
    import re

    return [
        ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
        ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
        ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
        ("Slack token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
        ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
        ("generic key", re.compile(
            r"(?i)\b(api[_-]?key|secret|token|password)\b\s*[:=]\s*['\"][A-Za-z0-9_\-./+]{16,}['\"]"
        )),
    ]


@dataclass(frozen=True)
class Finding:
    check: str
    status: str
    title: str
    detail: str
    hint: str = ""


def git_root(root: Path) -> Path | None:
    """The repository top level, or None when root is not inside git."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    out = proc.stdout.strip()
    return Path(out).resolve() if out else None


def tracked_files(root: Path) -> list[Path] | None:
    """Files tracked by git, or None when root is not the repository top level."""
    top = git_root(root)
    if top is None or top != root.resolve():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True, check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    names = proc.stdout.decode("utf-8", "replace").split("\0")
    return [Path(name) for name in names if name]


def read_text(path: Path, limit: int = MAX_TEXT_BYTES) -> str | None:
    """Decoded text, or None for binary or unreadable files."""
    try:
        with path.open("rb") as handle:
            data = handle.read(limit)
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", "replace")


def _root_names(root: Path) -> list[str]:
    try:
        return [p.name for p in root.iterdir()]
    except OSError:
        return []


def check_readme(root: Path) -> Finding:
    names = [n for n in _root_names(root) if n.lower().startswith("readme")]
    if not names:
        return Finding("readme", FAIL, "README", "No README file at the project root.",
                       "Add README.md with what it does, how to install and how to run.")
    text = read_text(root / names[0]) or ""
    if len(text) < 300:
        return Finding("readme", WARN, "README", f"{names[0]} is very short ({len(text)} characters).",
                       "Describe the project, install and usage in a few sections.")
    return Finding("readme", PASS, "README", f"{names[0]} present ({len(text)} characters).")


def check_license(root: Path) -> Finding:
    names = [n for n in _root_names(root) if n.upper().startswith(("LICENSE", "COPYING", "LICENCE"))]
    if not names:
        return Finding("license", WARN, "License", "No license file at the project root.",
                       "Choose a license (MIT is a common permissive default) and add LICENSE.")
    return Finding("license", PASS, "License", f"{names[0]} present.")


def check_manifest(root: Path) -> Finding:
    manifests = {
        "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "package.json",
        "Cargo.toml", "go.mod", "pom.xml", "Gemfile", "composer.json", "Pipfile",
        "environment.yml", "CMakeLists.txt",
    }
    found = sorted(n for n in _root_names(root) if n in manifests)
    if not found:
        return Finding("manifest", WARN, "Dependency manifest", "No dependency manifest at the root.",
                       "Add pyproject.toml, requirements.txt or the manifest of your language.")
    return Finding("manifest", PASS, "Dependency manifest", f"Found {', '.join(found)}.")


def check_tests(tracked: list[Path]) -> Finding:
    import re

    test_re = re.compile(
        r"(^|/)(tests?|__tests__)/|(^|/)test_[^/]*\.py$|_test\.(py|go)$|\.(test|spec)\.(js|ts|jsx|tsx)$"
    )
    names = [p.as_posix() for p in tracked]
    matches = [n for n in names if test_re.search(n)]
    if not matches:
        return Finding("tests", WARN, "Tests", "No test files found in tracked files.",
                       "Add at least one test file under tests/.")
    return Finding("tests", PASS, "Tests", f"{len(matches)} test file(s) tracked.")


def check_ci(tracked: list[Path]) -> Finding:
    names = [p.as_posix() for p in tracked]
    workflows = [n for n in names if n.startswith(".github/workflows/") and n.endswith((".yml", ".yaml"))]
    others = [n for n in names if n in {
        ".gitlab-ci.yml", ".travis.yml", "azure-pipelines.yml", "Jenkinsfile", ".circleci/config.yml",
    }]
    if not workflows and not others:
        return Finding("ci", WARN, "Continuous integration", "No CI workflow found.",
                       "Add .github/workflows/ci.yml that installs and runs the tests.")
    what = workflows[0] if workflows else others[0]
    return Finding("ci", PASS, "Continuous integration", f"Found {what}.")


def check_gitignore(root: Path) -> Finding:
    path = root / ".gitignore"
    if not path.is_file():
        return Finding("gitignore", WARN, "Git ignore", "No .gitignore at the root.",
                       "Ignore .env, virtualenvs, caches and build output.")
    text = read_text(path) or ""
    needed = {
        ".env": ".env",
        "venv": "venv",
        "pycache": "__pycache__",
    }
    missing = [label for key, label in needed.items() if key not in text.lower()]
    if missing:
        return Finding("gitignore", WARN, "Git ignore", "Missing ignore entries: " + ", ".join(missing) + ".",
                       "Add them so secrets, environments and caches are never committed.")
    return Finding("gitignore", PASS, "Git ignore", ".env, virtualenv and cache entries present.")


def check_env_tracked(tracked: list[Path]) -> Finding:
    bad = []
    for path in tracked:
        name = path.name.lower()
        if name == ".env" or (name.endswith(".env") and not name.endswith((".env.example", ".env.sample"))):
            bad.append(path.as_posix())
        if name.startswith(".env.") and not name.endswith((".example", ".sample", ".template")):
            bad.append(path.as_posix())
    if bad:
        return Finding("env-tracked", FAIL, "Environment file tracked",
                       "Tracked environment file(s): " + ", ".join(sorted(set(bad))),
                       "Remove them from git (git rm --cached) and rotate any values they held.")
    return Finding("env-tracked", PASS, "Environment file tracked", "No environment files tracked.")


def check_large_files(tracked: list[Path], max_file_mb: float, root: Path) -> Finding:
    limit = max_file_mb * 1024 * 1024
    large = []
    for rel in tracked:
        path = root / rel
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > limit:
            large.append(f"{rel.as_posix()} ({size / 1024 / 1024:.1f} MB)")
    if large:
        return Finding("large-files", WARN, "Large files",
                       f"{len(large)} tracked file(s) above {max_file_mb:g} MB: " + ", ".join(large[:5]),
                       "Use Git LFS or keep generated data out of git.")
    return Finding("large-files", PASS, "Large files", f"No tracked file above {max_file_mb:g} MB.")


def check_conflict_markers(tracked: list[Path], root: Path) -> Finding:
    hits = []
    for rel in tracked:
        text = read_text(root / rel)
        if text is None:
            continue
        lines = text.splitlines()
        opened = any(line.startswith("<<<<<<<") for line in lines)
        separated = any(line.strip() == "=======" for line in lines)
        closed = any(line.startswith(">>>>>>>") for line in lines)
        if opened and separated and closed:
            hits.append(rel.as_posix())
    if hits:
        return Finding("conflict-markers", FAIL, "Merge conflict markers",
                       "Unresolved markers in: " + ", ".join(hits[:5]),
                       "Resolve the conflicts before publishing.")
    return Finding("conflict-markers", PASS, "Merge conflict markers", "None found.")


def check_secrets(tracked: list[Path], root: Path) -> Finding:
    patterns = SECRET_PATTERNS or _patterns()
    hits: list[str] = []
    for rel in tracked:
        text = read_text(root / rel)
        if text is None:
            continue
        for label, pattern in patterns:
            match = pattern.search(text)
            if match:
                line = text.count("\n", 0, match.start()) + 1
                hits.append(f"{rel.as_posix()}:{line}: {label}")
    if hits:
        return Finding("secrets", FAIL, "Likely secrets",
                       "Possible secret(s) in tracked files (values hidden): " + "; ".join(hits[:8]),
                       "Remove the file or value from git history and rotate the secret.")
    return Finding("secrets", PASS, "Likely secrets", "No known secret pattern in tracked files.")


def run_checks(root: Path, max_file_mb: float = 10.0) -> list[Finding]:
    root = root.resolve()
    findings = [check_readme(root), check_license(root), check_manifest(root)]
    tracked = tracked_files(root)
    if tracked is None:
        findings.append(Finding("git", WARN, "Git repository",
                                "Not a git repository root; tracked-file checks were skipped.",
                                "Run repoready from the top level of the project repository."))
        return findings
    findings.extend([
        check_tests(tracked),
        check_ci(tracked),
        check_gitignore(root),
        check_env_tracked(tracked),
        check_large_files(tracked, max_file_mb, root),
        check_conflict_markers(tracked, root),
        check_secrets(tracked, root),
    ])
    return findings


def summarize(findings: list[Finding]) -> dict[str, int]:
    counts = {PASS: 0, WARN: 0, FAIL: 0}
    for finding in findings:
        counts[finding.status] += 1
    return counts


def worst_status(findings: list[Finding]) -> str:
    return max((f.status for f in findings), key=lambda s: STATUS_ORDER[s], default=PASS)
