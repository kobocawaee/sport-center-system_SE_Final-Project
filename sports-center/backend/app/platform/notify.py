"""通知協定與註冊點。預設為 no-op，實際實作由 Story 2.9 在啟動時註冊。"""
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from app.platform.uow import UnitOfWork


class Notifier(Protocol):
    def notify(self, uow: "UnitOfWork", member_id: int, event_type: str, payload: dict[str, Any]) -> None: ...


class NoopNotifier:
    def notify(self, uow: "UnitOfWork", member_id: int, event_type: str, payload: dict[str, Any]) -> None:
        return None


_notifier: Notifier = NoopNotifier()


def register_notifier(notifier: Notifier) -> None:
    global _notifier
    _notifier = notifier


def get_notifier() -> Notifier:
    return _notifier


def reset_notifier() -> None:
    global _notifier
    _notifier = NoopNotifier()
