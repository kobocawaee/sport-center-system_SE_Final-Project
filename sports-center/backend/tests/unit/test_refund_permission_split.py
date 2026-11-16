"""Story 6.3 審查補強：試算與退費依 source_type 檢查對應的權限鍵（Service 層）。

目前沒有任何角色只持有一邊的鍵，整合測試碰不到這條分支；這裡用假的 `allows` 造出「只有預約鍵」「只有票券鍵」的身分。
`_check_refund_keys` 在開交易之前執行：沒擋下時會往下走到 `open_uow(None, …)` 而丟出非 FORBIDDEN 的錯，測試因此失敗。
"""
import pytest

from app.modules.payments import service
from app.platform.auth import Principal
from app.platform.errors import DomainError

pytestmark = pytest.mark.unit

RESERVATION_KEYS = {"reserve", "cancel_reservation_for_member"}
TICKET_KEYS = {"request_refund", "refund_ticket_for_member"}
WHO = Principal(kind="staff", id=1, role="front_desk")


def only(monkeypatch, keys: set[str]) -> None:
    monkeypatch.setattr(service, "allows", lambda _principal, key: key in keys)


def forbidden(fn, *args) -> None:
    with pytest.raises(DomainError) as e:
        fn(None, None, WHO, *args)
    assert e.value.code == "FORBIDDEN"


@pytest.mark.parametrize("keys", [RESERVATION_KEYS, {"reserve"}, {"cancel_reservation_for_member"}])
def test_只有預約的鍵_試算與退費票券皆403(monkeypatch, keys):
    only(monkeypatch, keys)
    forbidden(service.refund_preview, "member_ticket", 1)
    forbidden(service.request_refund, "member_ticket", 1)


@pytest.mark.parametrize("keys", [TICKET_KEYS, {"request_refund"}, {"refund_ticket_for_member"}])
def test_只有票券的鍵_試算預約403(monkeypatch, keys):
    only(monkeypatch, keys)
    forbidden(service.refund_preview, "reservation", 1)


def test_只有票券的鍵_退費非票券來源先403而不是400(monkeypatch):
    only(monkeypatch, TICKET_KEYS)
    forbidden(service.request_refund, "reservation", 1)


def test_四鍵皆無_任何來源類型都403(monkeypatch):
    only(monkeypatch, set())
    for st in ("reservation", "member_ticket"):
        forbidden(service.refund_preview, st, 1)
        forbidden(service.request_refund, st, 1)
