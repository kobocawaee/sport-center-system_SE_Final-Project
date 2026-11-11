import pytest

from app.platform.notify import NoopNotifier, get_notifier, register_notifier, reset_notifier

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def _reset():
    reset_notifier()
    yield
    reset_notifier()


def test_預設為_noop_且不報錯():
    n = get_notifier()
    assert isinstance(n, NoopNotifier)
    assert n.notify(None, 1, "x", {}) is None


def test_註冊後替換_重置後復原():
    calls = []

    class Fake:
        def notify(self, uow, member_id, event_type, payload):
            calls.append((member_id, event_type, payload))

    fake = Fake()
    register_notifier(fake)
    assert get_notifier() is fake
    get_notifier().notify(None, 7, "e", {"a": 1})
    assert calls == [(7, "e", {"a": 1})]
    reset_notifier()
    assert isinstance(get_notifier(), NoopNotifier)
