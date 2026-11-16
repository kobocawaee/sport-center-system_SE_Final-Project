"""場地預約的付款來源（PayableSource，source_type=reservation）。不開交易、不 commit。"""
from datetime import datetime

from app.domain.refund import reservation_refund, reservation_refund_deadline
from app.domain.reservation_rules import check_cancellable, to_taipei
from app.modules.booking import repository as repo
from app.modules.identity import public as identity
from app.modules.payments.source import Prepared, RefundPreview
from app.modules.venues import public as venues
from app.platform.errors import DomainError

_PAID = ("confirmed", "in_use", "completed", "no_show")


def _check_payable(r: dict, now) -> None:
    if r["status"] in _PAID:
        raise DomainError("ALREADY_PAID")
    if r["status"] != "pending_payment":
        raise DomainError("RESERVATION_NOT_PAYABLE")
    if r["payment_deadline"] is None or now >= r["payment_deadline"]:  # 剛好等於期限即逾期
        raise DomainError("PAYMENT_DEADLINE_PASSED")


def _lock_and_load(uow, payer, reservation_id: int) -> dict:
    """鎖順序 member → venue → reservation（與 create_reservation 一致，避免死結）。"""
    r = repo.get_reservation(uow.session, reservation_id)
    if r is None or (payer.kind == "member" and payer.id != r["member_id"]):
        raise DomainError("NOT_FOUND")  # 他人的預約不鎖，也不洩漏存在
    if not identity.lock_member(uow, r["member_id"]):
        raise DomainError("NOT_FOUND")
    if venues.get_venue(uow, r["venue_id"], for_update=True) is None:
        raise DomainError("NOT_FOUND")
    locked = repo.get_reservation(uow.session, reservation_id, for_update=True)
    if locked is None:
        raise DomainError("NOT_FOUND")
    return locked


def cancel_refund(uow, r: dict) -> tuple[int, int, str, datetime | None]:
    """取消這筆預約的 (已付金額, 可退金額, basis, 全額退費截止時間)。待繳費尚未付款：(0, 0, 'unpaid', None)。
    退費期限天數取自規則參數 `reservation_cancel_refund_days_before`，純函式不讀資料庫。"""
    if r["status"] == "pending_payment":
        return 0, 0, "unpaid", None
    days = int(uow.rules.get("reservation_cancel_refund_days_before"))
    refundable = reservation_refund(r["amount_payable"], r["use_date"], uow.now, days)
    return r["amount_payable"], refundable, "full" if refundable > 0 else "after_deadline", reservation_refund_deadline(r["use_date"], days)


class ReservationSource:
    def prepare(self, uow, payer, target: int) -> Prepared:
        r = _lock_and_load(uow, payer, target)
        _check_payable(r, uow.now)
        s, e = to_taipei(r["start_at"]), to_taipei(r["end_at"])
        return Prepared(
            member_id=r["member_id"],
            amount=r["amount_payable"],
            item_name=f"{r['venue_name']} {s:%m/%d %H:%M}–{e:%H:%M}",
        )

    def apply_paid(self, uow, payer, target: int, method: str) -> int:
        r = _lock_and_load(uow, payer, target)
        _check_payable(r, uow.now)
        if not repo.confirm_reservation(uow.session, r["id"], uow.now):
            raise DomainError("RESERVATION_NOT_PAYABLE")
        return r["id"]

    def lock_for_refund(self, uow, source_id: int) -> int:
        """鎖順序 member → venue → reservation（同 `_lock_and_load`），但不做 payer 本人檢查：
        權限由 Story 6.2、6.3 的呼叫端負責。回傳預約的 member_id。"""
        r = repo.get_reservation(uow.session, source_id)
        if r is None or not identity.lock_member(uow, r["member_id"]):
            raise DomainError("NOT_FOUND")
        if venues.get_venue(uow, r["venue_id"], for_update=True) is None:
            raise DomainError("NOT_FOUND")
        locked = repo.get_reservation(uow.session, source_id, for_update=True)
        if locked is None:
            raise DomainError("NOT_FOUND")
        return locked["member_id"]

    def request_refund(self, uow, payer, source_id: int):
        """預約退款一律走 Story 6.2 的取消預約，不經 `POST /payments/refund`（service 層已擋，這裡是最後防線）。"""
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "source_type", "reason": "預約請改用取消預約"}]})

    def refund_preview(self, uow, payer, source_id: int) -> RefundPreview:
        """唯讀試算（Story 6.2）：不鎖列、不寫資料；與取消共用 `check_cancellable`，不可取消者拋同樣的錯誤。"""
        r = repo.get_reservation(uow.session, source_id)
        if r is None or (payer.kind == "member" and payer.id != r["member_id"]):
            raise DomainError("NOT_FOUND")  # 他人的預約先於取消資格判斷，不洩漏存在與狀態
        check_cancellable(r["status"], r["start_at"], uow.now, r["payment_deadline"])
        paid, refundable, basis, deadline = cancel_refund(uow, r)
        s, e = to_taipei(r["start_at"]), to_taipei(r["end_at"])
        return RefundPreview(
            member_id=r["member_id"],
            item_name=f"{r['venue_name']} {s:%m/%d %H:%M}–{e:%H:%M}",
            paid_amount=paid,
            refundable_amount=refundable,
            basis=basis,
            refund_deadline=deadline,
        )

    def apply_refunded(self, uow, source_id: int, amount: int) -> None:
        """只確認預約存在，不改預約狀態。

        分工：取消預約（狀態改 `cancelled`、釋出時段）由 Story 6.2、6.4 在呼叫 `payments.refund` 之前完成；
        本方法不檢查狀態，也不判斷退費金額是否合理。
        """
        if repo.get_reservation(uow.session, source_id) is None:
            raise DomainError("NOT_FOUND")
