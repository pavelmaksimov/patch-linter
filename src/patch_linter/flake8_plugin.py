"""Flake8 plugin for patch-linter."""

from __future__ import annotations

import ast
from collections.abc import Generator
from pathlib import Path
from typing import Any

from patch_linter import __version__
from patch_linter.checker import analyze_source


class PatchLinter:
    """Flake8 extension that reports PATCH001 for patch / monkeypatch usage."""

    name = "patch-linter"
    version = __version__

    def __init__(
        self,
        tree: ast.AST,
        filename: str = "stdin",
        lines: list[str] | None = None,
    ) -> None:
        self.tree = tree
        self.filename = filename
        self.lines = lines

    def run(self) -> Generator[tuple[int, int, str, type[Any]], None, None]:
        if self.filename in {"stdin", "-", ""}:
            return

        path = Path(self.filename)
        source: str | None = None
        if self.lines is not None:
            source = "\n".join(self.lines)
            if self.lines and not source.endswith("\n"):
                # Preserve last line without forcing an extra blank for AST
                pass
        else:
            try:
                source = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                return

        if source is None:
            return

        for issue in analyze_source(source, path, tree=self.tree):
            # Flake8 column is 0-based; our Issue.col is 1-based for CLI links.
            yield issue.line_num, max(issue.col - 1, 0), issue.message, type(self)
