"""Command line entry point for RepoReady."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from repoready.checks import FAIL, WARN, run_checks, summarize
from repoready.report import render_json, render_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="repoready",
        description="Check a local project before you publish it on GitHub.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan", help="check one project directory")
    scan.add_argument("path", nargs="?", default=".", help="project directory (default: .)")
    scan.add_argument("--format", choices=["markdown", "json"], default="markdown")
    scan.add_argument("--output", type=Path, help="write the report to this file instead of stdout")
    scan.add_argument("--max-file-mb", type=float, default=10.0, help="large-file threshold in MB (default: 10)")
    scan.add_argument("--strict", action="store_true", help="exit with 1 when there are warnings too")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 2

    findings = run_checks(root, max_file_mb=args.max_file_mb)
    checked_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if args.format == "json":
        text = render_json(findings, root, checked_at)
    else:
        text = render_markdown(findings, root, checked_at)

    if args.output:
        args.output.write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(text, end="")

    counts = summarize(findings)
    if counts[FAIL]:
        return 1
    if args.strict and counts[WARN]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
