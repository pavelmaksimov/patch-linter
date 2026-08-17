"""Clean examples: patch-linter must report nothing."""


def process_data(repository):
    return repository.get_all()


def test_with_injected_fake():
    class FakeRepo:
        def get_all(self):
            return [1, 2, 3]

    assert process_data(FakeRepo()) == [1, 2, 3]


def patch(value):
    """Local helper named patch — must not be flagged."""
    return value


def test_local_patch_helper():
    assert patch("ok") == "ok"


class Client:
    def patch(self, url: str) -> str:
        return url


def test_client_patch_method():
    assert Client().patch("/api") == "/api"


def test_monkeypatch_unused(monkeypatch):
    assert monkeypatch is not None
