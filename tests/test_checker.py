from pathlib import Path

from patch_linter.checker import analyze_file, analyze_source, line_has_noqa


def _issues(tmp_path: Path, source: str):
    path = tmp_path / "test_sample.py"
    path.write_text(source, encoding="utf-8")
    return analyze_file(path)


def test_detects_unittest_patch_decorator(tmp_path: Path):
    source = '''
from unittest.mock import patch

@patch("module.function")
def test_function(mock_function):
    mock_function.return_value = "mocked"
'''
    issues = _issues(tmp_path, source)
    assert len(issues) == 1
    assert "PATCH001" in issues[0].message
    assert issues[0].col >= 1


def test_detects_patch_alias(tmp_path: Path):
    source = '''
from unittest.mock import patch as p

@p("module.function")
def test_function(mock_function):
    pass
'''
    issues = _issues(tmp_path, source)
    assert len(issues) == 1


def test_detects_mock_patch_via_module(tmp_path: Path):
    source = '''
from unittest import mock

def test_function():
    with mock.patch("module.function") as mocked:
        mocked.return_value = 1
'''
    issues = _issues(tmp_path, source)
    assert len(issues) == 1


def test_detects_unittest_mock_patch_full(tmp_path: Path):
    source = '''
import unittest

def test_function():
    with unittest.mock.patch("module.function"):
        pass
'''
    issues = _issues(tmp_path, source)
    assert len(issues) == 1


def test_detects_patch_object_dict_multiple_stopall(tmp_path: Path):
    source = '''
from unittest.mock import patch

def test_function():
    with patch.object(object, "x", 1):
        pass
    with patch.dict("os.environ", {"A": "1"}):
        pass
    with patch.multiple("module", a=1):
        pass
    patch.stopall()
'''
    issues = _issues(tmp_path, source)
    assert len(issues) == 4


def test_detects_import_unittest_mock_as(tmp_path: Path):
    source = '''
import unittest.mock as um

def test_function():
    with um.patch("module.function"):
        pass
'''
    issues = _issues(tmp_path, source)
    assert len(issues) == 1


def test_detects_monkeypatch_setattr(tmp_path: Path):
    source = '''
def test_function(monkeypatch):
    monkeypatch.setattr("module.function", lambda: "mocked")
'''
    issues = _issues(tmp_path, source)
    assert len(issues) == 1


def test_detects_monkeypatch_other_methods(tmp_path: Path):
    source = '''
def test_function(monkeypatch):
    monkeypatch.setenv("A", "1")
    monkeypatch.delenv("A", raising=False)
    monkeypatch.chdir("/tmp")
'''
    issues = _issues(tmp_path, source)
    assert len(issues) == 3


def test_detects_monkeypatch_class_instance(tmp_path: Path):
    source = '''
from pytest import MonkeyPatch

def test_function():
    mp = MonkeyPatch()
    mp.setattr("module.function", lambda: 1)
'''
    issues = _issues(tmp_path, source)
    assert len(issues) == 1


def test_noqa_patch001_suppresses(tmp_path: Path):
    source = '''
from unittest.mock import patch

@patch("module.function")  # noqa: PATCH001
def test_function(mock_function):
    pass
'''
    issues = _issues(tmp_path, source)
    assert issues == []


def test_bare_noqa_suppresses(tmp_path: Path):
    source = '''
from unittest.mock import patch

@patch("module.function")  # noqa
def test_function(mock_function):
    pass
'''
    issues = _issues(tmp_path, source)
    assert issues == []


def test_noqa_other_code_does_not_suppress(tmp_path: Path):
    source = '''
from unittest.mock import patch

@patch("module.function")  # noqa: E501
def test_function(mock_function):
    pass
'''
    issues = _issues(tmp_path, source)
    assert len(issues) == 1


def test_ignores_custom_patch_function(tmp_path: Path):
    source = '''
def patch(x):
    return x

def test_function():
    patch("hello")
'''
    issues = _issues(tmp_path, source)
    assert issues == []


def test_ignores_client_patch(tmp_path: Path):
    source = '''
class Client:
    def patch(self, url):
        return url

def test_function():
    Client().patch("/api")
'''
    issues = _issues(tmp_path, source)
    assert issues == []


def test_ignores_mocker_patch(tmp_path: Path):
    source = '''
def test_function(mocker):
    mocker.patch("module.function")
'''
    issues = _issues(tmp_path, source)
    assert issues == []


def test_ignores_monkeypatch_param_without_call(tmp_path: Path):
    source = '''
def test_function(monkeypatch):
    assert monkeypatch is not None
'''
    issues = _issues(tmp_path, source)
    assert issues == []


def test_syntax_error_returns_empty(tmp_path: Path, capsys):
    path = tmp_path / "bad.py"
    path.write_text("def (\n", encoding="utf-8")
    assert analyze_file(path) == []
    err = capsys.readouterr().err
    assert "syntax error" in err.lower() or "Warning" in err


def test_issue_format_is_clickable(tmp_path: Path):
    source = '''
from unittest.mock import patch

@patch("x")
def test_function(m):
    pass
'''
    issues = _issues(tmp_path, source)
    formatted = issues[0].format()
    assert formatted.startswith(str(issues[0].filepath.resolve()))
    assert ":PATCH001 " in formatted.replace(" ", "") or "PATCH001" in formatted
    # path:line:col:
    parts = formatted.split(":", 3)
    assert parts[1].isdigit()
    assert parts[2].isdigit()


def test_line_has_noqa_helpers():
    assert line_has_noqa("x  # noqa")
    assert line_has_noqa("x  # noqa: PATCH001")
    assert line_has_noqa("x  # noqa: E501, PATCH001")
    assert not line_has_noqa("x  # noqa: E501")
    assert not line_has_noqa("x  # no comment")


def test_analyze_source_with_tree(tmp_path: Path):
    import ast

    source = "from unittest.mock import patch\n\n@patch('a')\ndef t(m):\n    pass\n"
    tree = ast.parse(source)
    path = tmp_path / "t.py"
    issues = analyze_source(source, path, tree=tree)
    assert len(issues) == 1
