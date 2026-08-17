"""Bad examples: patch-linter must report PATCH001 for each marked line."""

from unittest.mock import patch


@patch("module.function")
def test_decorator(mock_function):
    mock_function.return_value = "mocked"


def test_context_manager():
    with patch("module.function") as mock_function:
        mock_function.return_value = "mocked"


def test_monkeypatch(monkeypatch):
    monkeypatch.setattr("module.function", lambda: "mocked")
