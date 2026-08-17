# Changelog

## [1.0.0] - 2026-08-17

### Added

- Detect `unittest.mock.patch` usage in tests (decorators, context managers, `patch.object` /
  `patch.dict` / `patch.multiple` / `patch.stopall`), including import aliases.
- Detect pytest `monkeypatch` mutation methods (`setattr`, `delattr`, `setitem`, …).
- CLI `patch-linter` with clickable `path:line:col: PATCH001 …` diagnostics.
- Flake8 plugin (`PATCH` / `PATCH001`).
- Suppress with `# noqa` or `# noqa: PATCH001`.
