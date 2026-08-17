"""AST checker for forbidden patch / monkeypatch usage."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

from patch_linter import CODE, MESSAGE
from patch_linter.imports import (
    MONKEYPATCH_METHODS,
    ImportBindings,
    collect_imports,
)
from patch_linter.models import Issue

SKIP_DIRS = frozenset({"__pycache__", ".venv", "venv", ".git", ".tox", ".mypy_cache", ".ruff_cache"})

# flake8/ruff style: ``# noqa`` or ``# noqa: PATCH001,E501``
_NOQA_RE = re.compile(
    r"#\s*noqa\b(?::\s*(.*))?",
    re.IGNORECASE,
)
_CODE_SPLIT_RE = re.compile(r"[,\s]+")


def line_has_noqa(line: str, code: str = CODE) -> bool:
    match = _NOQA_RE.search(line)
    if not match:
        return False
    codes = match.group(1)
    if codes is None or codes.strip() == "":
        return True
    return code.upper() in {c.strip().upper() for c in _CODE_SPLIT_RE.split(codes) if c.strip()}


def analyze_source(
    source: str,
    filepath: Path,
    *,
    tree: ast.AST | None = None,
) -> list[Issue]:
    """Analyze Python source; return issues (empty on parse failure)."""
    lines = source.splitlines()
    if tree is None:
        try:
            tree = ast.parse(source, filename=str(filepath))
        except SyntaxError as exc:
            print(
                f"Warning: skipping {filepath.resolve()}: syntax error: {exc}",
                file=sys.stderr,
            )
            return []

    bindings = collect_imports(tree)
    visitor = PatchVisitor(bindings=bindings, filepath=filepath, lines=lines)
    visitor.visit(tree)
    return visitor.issues


def analyze_file(filepath: Path) -> list[Issue]:
    path = filepath.resolve()
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        print(f"Warning: skipping {path}: decode error: {exc}", file=sys.stderr)
        return []
    return analyze_source(content, path)


def iter_python_files(root: Path) -> list[Path]:
    root = root.resolve()
    if root.is_file():
        return [root] if root.suffix == ".py" else []

    files: list[Path] = []
    for path in root.rglob("*.py"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        files.append(path)
    return sorted(files)


def analyze_paths(paths: list[Path]) -> list[Issue]:
    issues: list[Issue] = []
    for raw in paths:
        path = Path(raw)
        if not path.exists():
            print(f"Warning: path does not exist: {path}", file=sys.stderr)
            continue
        for file in iter_python_files(path):
            issues.extend(analyze_file(file))
    return issues


class PatchVisitor(ast.NodeVisitor):
    def __init__(
        self,
        bindings: ImportBindings,
        filepath: Path,
        lines: list[str],
    ) -> None:
        self.bindings = bindings
        self.filepath = filepath
        self.lines = lines
        self.issues: list[Issue] = []
        # Names that refer to a MonkeyPatch fixture / instance
        self._monkey_names: set[str] = {"monkeypatch"}

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        # Pytest injects the fixture by parameter name ``monkeypatch``.
        for arg in _iter_args(node.args):
            if arg.arg == "monkeypatch":
                self._monkey_names.add("monkeypatch")
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if self._is_monkeypatch_ctor(node.value):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    self._monkey_names.add(target.id)
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value is not None and self._is_monkeypatch_ctor(node.value):
            if isinstance(node.target, ast.Name):
                self._monkey_names.add(node.target.id)
        self.generic_visit(node)

    def visit_With(self, node: ast.With) -> None:
        self._visit_with(node)

    def visit_AsyncWith(self, node: ast.AsyncWith) -> None:
        self._visit_with(node)

    def _visit_with(self, node: ast.With | ast.AsyncWith) -> None:
        for item in node.items:
            if self._is_monkeypatch_ctor(item.context_expr) and item.optional_vars is not None:
                if isinstance(item.optional_vars, ast.Name):
                    self._monkey_names.add(item.optional_vars.id)
            # ``with monkeypatch.context() as m`` — context() is itself flagged
            if (
                isinstance(item.context_expr, ast.Call)
                and self._is_monkeypatch_method_call(item.context_expr)
                and item.optional_vars is not None
                and isinstance(item.optional_vars, ast.Name)
            ):
                self._monkey_names.add(item.optional_vars.id)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if self.bindings.is_patch_call_func(node.func):
            self._maybe_add_issue(node)
        elif self._is_monkeypatch_method_call(node):
            self._maybe_add_issue(node)
        self.generic_visit(node)

    def _is_monkeypatch_ctor(self, node: ast.AST) -> bool:
        return isinstance(node, ast.Call) and self.bindings.is_monkeypatch_class(node.func)

    def _is_monkeypatch_method_call(self, node: ast.Call) -> bool:
        func = node.func
        if not isinstance(func, ast.Attribute):
            return False
        if func.attr not in MONKEYPATCH_METHODS:
            return False
        return self._is_monkeypatch_receiver(func.value)

    def _is_monkeypatch_receiver(self, node: ast.AST) -> bool:
        if isinstance(node, ast.Name):
            return node.id in self._monkey_names
        # MonkeyPatch().setattr(...)
        if isinstance(node, ast.Call) and self.bindings.is_monkeypatch_class(node.func):
            return True
        return False

    def _maybe_add_issue(self, node: ast.AST) -> None:
        line_num = getattr(node, "lineno", 1)
        col = getattr(node, "col_offset", 0) + 1
        code_line = self.lines[line_num - 1] if 0 < line_num <= len(self.lines) else ""
        if line_has_noqa(code_line):
            return
        self.issues.append(
            Issue(
                filepath=self.filepath,
                line_num=line_num,
                col=col,
                message=f"{CODE} {MESSAGE}",
                code_line=code_line.strip(),
            )
        )


def _iter_args(args: ast.arguments):
    yield from args.posonlyargs
    yield from args.args
    yield from args.kwonlyargs
    if args.vararg is not None:
        yield args.vararg
    if args.kwarg is not None:
        yield args.kwarg
