"""Resolve import aliases for unittest.mock.patch and pytest.MonkeyPatch."""

from __future__ import annotations

import ast

ModulePath = tuple[str, ...]

PATCH_PATH: ModulePath = ("unittest", "mock", "patch")
MONKEYPATCH_CLASS_PATH: ModulePath = ("pytest", "MonkeyPatch")

PATCH_API_ATTRS = frozenset({"object", "dict", "multiple", "stopall"})

MONKEYPATCH_METHODS = frozenset(
    {
        "setattr",
        "delattr",
        "setitem",
        "delitem",
        "setenv",
        "delenv",
        "syspath_prepend",
        "chdir",
        "context",
        "undo",
    }
)


class ImportBindings:
    """Maps local names to dotted import paths."""

    def __init__(self) -> None:
        self._names: dict[str, ModulePath] = {}

    def bind(self, name: str, path: ModulePath) -> None:
        self._names[name] = path

    def get(self, name: str) -> ModulePath | None:
        return self._names.get(name)

    def resolve(self, node: ast.AST) -> ModulePath | None:
        """Resolve Name / Attribute chain to a module path, if known."""
        parts = _attr_parts(node)
        if not parts:
            return None

        head = self._names.get(parts[0])
        if head is None:
            # Bare ``unittest.mock.patch`` without import of ``unittest`` still
            # works if the full chain is written out and unittest is a real
            # top-level name we treat as itself when present as Name.
            if parts[0] in {"unittest", "pytest"}:
                return tuple(parts)
            return None
        return head + tuple(parts[1:])

    def is_patch_root(self, node: ast.AST) -> bool:
        return self.resolve(node) == PATCH_PATH

    def is_patch_call_func(self, node: ast.AST) -> bool:
        """True if ``node`` is patch(...) or patch.object/dict/multiple/stopall."""
        if self.is_patch_root(node):
            return True
        if isinstance(node, ast.Attribute) and node.attr in PATCH_API_ATTRS:
            return self.is_patch_root(node.value)
        return False

    def is_monkeypatch_class(self, node: ast.AST) -> bool:
        return self.resolve(node) == MONKEYPATCH_CLASS_PATH


def collect_imports(tree: ast.AST) -> ImportBindings:
    bindings = ImportBindings()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".", 1)[0]
                path = tuple(alias.name.split("."))
                # ``import unittest.mock as um`` → um = (unittest, mock)
                # ``import unittest`` → unittest = (unittest,)
                if alias.asname:
                    bindings.bind(alias.asname, path)
                else:
                    # Only bind the top-level name for ``import a.b.c``
                    bindings.bind(local, (path[0],))
        elif isinstance(node, ast.ImportFrom):
            if node.module is None:
                continue
            base = tuple(node.module.split("."))
            for alias in node.names:
                if alias.name == "*":
                    continue
                local = alias.asname or alias.name
                bindings.bind(local, base + (alias.name,))
    return bindings


def _attr_parts(node: ast.AST) -> list[str] | None:
    if isinstance(node, ast.Name):
        return [node.id]
    if isinstance(node, ast.Attribute):
        parent = _attr_parts(node.value)
        if parent is None:
            return None
        return parent + [node.attr]
    return None
