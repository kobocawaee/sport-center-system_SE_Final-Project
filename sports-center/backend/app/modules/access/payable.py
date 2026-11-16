"""會員票券的付款來源（PayableSource，source_type=member_ticket）。不開交易、不 commit。

`target`：會員自己買是 `ticket_type_id`；員工代買（Story 5.4）是 `CounterTarget`。
付款前沒有來源列，重複購買只靠 Idempotency-Key 擋（付款後才建立票券）。
"""
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from app.domain.pricing import simple_amount
from app.domain.refund import check_refundable, punch_card_refund, single_or_monthly_refund
from app.modules.access import repository as repo
from app.modules.identity import public as identity
from app.modules.payments import service as payments
from app.modules.payments.source import Prepared, RefundPreview, RefundResult
from app.modules.venues import public as venues
from app.platform.clock import taipei_date
from app.platform.errors import DomainError


@dataclass(frozen=True)
class CounterTarget:
    """員工代買的 target：指定會員與票種（會員自己買時 target 只是 ticket_type_id）。"""

    member_id: int
    ticket_type_id: int


def _resolve(payer, target) -> tuple[int, int]:
    """回傳 (member_id, ticket_type_id)；target 型別與付款者不符一律 FORBIDDEN。"""
    if payer.kind == "member" and isinstance(target, int):
        return payer.id, target
    if payer.kind == "staff" and isinstance(target, CounterTarget):
        return target.member_id, target.ticket_type_id
    raise DomainError("FORBIDDEN")


def _lock_and_load(uow, member_id: int, ticket_type_id: int) -> dict:
    """鎖順序 member → ticket_type（與 ReservationSource 一致，避免死結）。

    prepare 與 apply_paid 都經這裡：兩者在 `pay()` 的同一個交易內，從讀價到建票之間票種不會被改價或下架。
    """
    if not identity.lock_member(uow, member_id):
        raise DomainError("NOT_FOUND")
    t = repo.get_ticket_type(uow.session, ticket_type_id, for_update=True)
    if t is None:
        raise DomainError("NOT_FOUND")
    if t["status"] != "active":
        raise DomainError("TICKET_TYPE_UNAVAILABLE")
    # 場地維修中／停用時不賣（Story 6.4）；不自動下架票種，恢復開放後可直接再賣。
    # 讀場地不上鎖，鎖順序維持 member → ticket_type（不得先鎖 venue）。
    venue = venues.get_venue(uow, t["venue_id"]) if t.get("venue_id") is not None else None
    if venue is not None and venue["status"] != "open":
        raise DomainError("TICKET_VENUE_UNAVAILABLE")
    return t


def _load_refund_state(uow, payer, ticket_id: int) -> dict:
    """讀票券的退費判斷資料；不存在或會員非本人 → NOT_FOUND（先於任何資格判斷）。不鎖。"""
    t = repo.get_ticket_refund_state(uow.session, ticket_id, taipei_date(uow.now))
    if t is None or (payer.kind == "member" and payer.id != t["member_id"]):
        raise DomainError("NOT_FOUND")
    return t


def _refund_quote(uow, t: dict) -> tuple[int, int, str, Decimal | None]:
    """(付款金額, 可退金額, basis, 手續費比例)；不可退者拋 DomainError。試算、退費與清單共用 `check_refundable`。"""
    check_refundable(t["effective_status"], t["kind"], t["in_field"], t["ever_entered"])
    paid = t["amount_payable"]
    if t["kind"] == "punch_card":
        fee_rate = Decimal(uow.rules.get("punch_card_fee_rate"))
        return paid, punch_card_refund(paid, t["remaining_uses"], t["total_uses"], fee_rate), "punch_card", fee_rate
    return paid, single_or_monthly_refund(paid, t["ever_entered"]), "full", None


def _amount(uow, member_id: int, price: int) -> int:
    category = identity.get_member_category(uow, member_id)
    if category is None:
        raise DomainError("NOT_FOUND")
    rate = identity.get_discount_rate(uow, category, taipei_date(uow.now))
    return simple_amount(price, rate)


class MemberTicketSource:
    def prepare(self, uow, payer, target) -> Prepared:
        member_id, ticket_type_id = _resolve(payer, target)
        t = _lock_and_load(uow, member_id, ticket_type_id)
        return Prepared(member_id=member_id, amount=_amount(uow, member_id, t["price"]), item_name=t["name"])

    def apply_paid(self, uow, payer, target, method: str) -> int:
        member_id, ticket_type_id = _resolve(payer, target)
        t = _lock_and_load(uow, member_id, ticket_type_id)  # kind、venue_id 與次數都從「鎖住的」票種列複製
        start = taipei_date(uow.now)
        if t["kind"] == "monthly":
            total = remaining = None
        elif t["kind"] == "single":
            total = remaining = 1
        else:
            total = remaining = t["uses"]
        return repo.insert_member_ticket(
            uow.session,
            member_id=member_id,
            ticket_type_id=t["id"],
            venue_id=t["venue_id"],
            kind=t["kind"],
            total_uses=total,
            remaining_uses=remaining,
            start_date=start,
            end_date=start + timedelta(days=t["valid_days"] - 1),
            amount_payable=_amount(uow, member_id, t["price"]),
            created_at=uow.now,
        )

    def lock_for_refund(self, uow, source_id: int) -> int:
        """鎖順序 member → member_ticket；不做本人檢查（由 Story 6.3 呼叫端負責）。回傳票券的 member_id。"""
        member_id = repo.get_member_ticket_owner(uow.session, source_id)
        if member_id is None or not identity.lock_member(uow, member_id):
            raise DomainError("NOT_FOUND")
        if repo.lock_member_ticket(uow.session, source_id) is None:
            raise DomainError("NOT_FOUND")
        return member_id

    def refund_preview(self, uow, payer, source_id: int) -> RefundPreview:
        """唯讀試算（Story 6.3）：不鎖列、不寫資料；本人檢查先於能不能退的判斷（他人的票券一律 404，不洩漏狀態）。"""
        t = _load_refund_state(uow, payer, source_id)
        paid, amount, basis, fee_rate = _refund_quote(uow, t)
        return RefundPreview(
            member_id=t["member_id"],
            item_name=t["ticket_name"],
            paid_amount=paid,
            refundable_amount=amount,
            basis=basis,
            refund_deadline=None,
            remaining_uses=t["remaining_uses"] if basis == "punch_card" else None,
            total_uses=t["total_uses"] if basis == "punch_card" else None,
            fee_rate=fee_rate,
        )

    def request_refund(self, uow, payer, source_id: int) -> RefundResult:
        """票券退費（Story 6.3）。鎖順序 member → member_ticket（`lock_for_refund`），呼叫前不持有其他鎖。

        ① 本人檢查（不鎖）② 鎖 ③ 鎖後另開 statement 讀有效狀態、在場中、曾入場（入場與離場也先鎖 member，故不必另鎖 entry）
        ④ `check_refundable` ⑤ 算金額 ⑥ 金額 > 0 才呼叫 `payments.refund`（它會重鎖同樣的列，無妨），為 0 則不寫退款列、直接作廢票券。
        """
        _load_refund_state(uow, payer, source_id)  # 本人檢查先於一切（他人的不鎖）
        self.lock_for_refund(uow, source_id)
        t = _load_refund_state(uow, payer, source_id)  # 鎖之後重讀，資格以鎖內為準
        _paid, amount, _basis, _fee = _refund_quote(uow, t)
        if amount <= 0:
            self.apply_refunded(uow, source_id, 0)
            return RefundResult(refund_id=None, refund_amount=0)
        return RefundResult(refund_id=payments.refund(uow, payer, "member_ticket", source_id, amount), refund_amount=amount)

    def apply_refunded(self, uow, source_id: int, amount: int) -> None:
        """把票券改為 `refunded`；已是 `refunded` 時維持原狀、不丟錯。

        「哪些票可退」與退費金額試算屬 Story 6.3，這裡不檢查有效狀態。
        """
        if not repo.mark_refunded(uow.session, source_id):
            raise DomainError("NOT_FOUND")
