"""End-to-end checks: fixtures + CLI behave as documented."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

from patch_linter.checker import analyze_file, analyze_paths
from patch_linter.cli import main
from patch_linter.flake8_plugin import PatchLinter

FIXTURES = Path(__file__).parent / "fixtures"
BAD = FIXTURES / "bad_patches.py"
CLEAN = FIXTURES / "clean_tests.py"


def test_fixture_bad_patches_reports_expected_count():
    issues = analyze_file(BAD)
    assert len(issues) == 3
    assert all("PATCH001" in i.message for i in issues)
    lines = {i.line_num for i in issues}
    # decorator, context manager, monkeypatch.setattr
    assert lines == {6, 12, 17}


def test_fixture_clean_tests_reports_nothing():
    assert analyze_file(CLEAN) == []


def test_analyze_paths_directory_finds_only_bad():
    issues = analyze_paths([FIXTURES])
    bad_only = [i for i in issues if i.filepath.resolve() == BAD.resolve()]
    clean_hits = [i for i in issues if i.filepath.resolve() == CLEAN.resolve()]
    assert len(bad_only) == 3
    assert clean_hits == []


def test_cli_fails_on_bad_fixture(capsys):
    with pytest.raises(SystemExit) as exc:
        main([str(BAD)])
    assert exc.value.code == 1
    err = capsys.readouterr().err
    assert "PATCH001" in err
    assert str(BAD.resolve()) in err
    # clickable path:line:col:
    assert f"{BAD.resolve()}:" in err
    assert err.count("PATCH001") == 3


def test_cli_succeeds_on_clean_fixture(capsys):
    main([str(CLEAN)])
    out = capsys.readouterr().out
    assert "All checks have been successful!" in out


def test_cli_subprocess_matches_library():
    result = subprocess.run(
        [sys.executable, "-m", "patch_linter.cli", str(BAD)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "PATCH001" in result.stderr
    assert str(BAD.resolve()) in result.stderr

    ok = subprocess.run(
        [sys.executable, "-m", "patch_linter.cli", str(CLEAN)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok.returncode == 0
    assert "successful" in ok.stdout.lower()


def test_flake8_plugin_on_bad_fixture():
    source = BAD.read_text(encoding="utf-8")
    tree = ast.parse(source)
    plugin = PatchLinter(tree=tree, filename=str(BAD), lines=source.splitlines())
    findings = list(plugin.run())
    assert len(findings) == 3
    for line, col, message, checker in findings:
        assert line in {6, 12, 17}
        assert col >= 0
        assert message.startswith("PATCH001")
        assert checker is PatchLinter


def test_flake8_plugin_on_clean_fixture():
    source = CLEAN.read_text(encoding="utf-8")
    tree = ast.parse(source)
    plugin = PatchLinter(tree=tree, filename=str(CLEAN), lines=source.splitlines())
    assert list(plugin.run()) == []
