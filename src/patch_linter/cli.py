"""Command-line entry point for patch-linter."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from patch_linter.checker import analyze_paths


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Forbid unittest.mock.patch and pytest monkeypatch in tests",
    )
    parser.add_argument(
        "paths",
        nargs="+",
        type=Path,
        help="Test files or directories to analyze",
    )
    args = parser.parse_args(argv)

    issues = analyze_paths(list(args.paths))
    for issue in issues:
        print(issue.format(), file=sys.stderr)

    if issues:
        print(f"Found {len(issues)} patch usage problem(s).", file=sys.stderr)
        sys.exit(1)

    print("All checks have been successful!")


if __name__ == "__main__":
    main()
