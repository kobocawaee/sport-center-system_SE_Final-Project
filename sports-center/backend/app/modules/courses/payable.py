"""課程報名的付款來源（PayableSource，source_type=enrollment）。不開交易、不 commit。

`target`＝場次 id（付款前沒有來源列；付款後才建立 `enrolled` 報名）。只有會員可報名。
鎖順序 member → course_session（→ enrollment，退款時）；與停課（member → course → session）一致。
"""
from app.domain.pricing import simple_amount
from app.modules.compliance import public as compliance
from app.modules.courses import repository as repo
from app.modules.identity import public as identity
from app.modules.payments.source import Prepared, RefundPreview, RefundResult
from app.platform.clock import taipei_date
from app.platform.errors import DomainError


def member_amount(uow, member_id: int, price: int) -> int:
    """課程實付金額：價格 × 交易當天的身分別折扣（清單與付款共用，AD-7）。"""
    category = identity.get_member_category(uow, member_id)
    if category is None:
        raise DomainError("NOT_FOUND")
    return simple_amount(price, identity.get_discount_rate(uow, category, taipei_date(uow.now)))


def lock_and_check_enrollable(uow, payer, session_id: int) -> tuple[int, dict]:
    """鎖會員與場次後依序檢查到 `ALREADY_ENROLLED` 為止；回傳 (member_id, 場次列)。
    付款報名（prepare／apply_paid）與加入候補（8.4）共用，不複製。"""
    if payer.kind != "member":
        raise DomainError("FORBIDDEN")
    member_id = payer.id
    if not identity.lock_member(uow, member_id):
        raise DomainError("NOT_FOUND")
    s = repo.get_session_for_enroll(uow.session, session_id, for_update=True)
    if s is None:
        raise DomainError("NOT_FOUND")
    compliance.assert_not_suspended(uow, member_id, taipei_date(uow.now))
    if s["course_status"] != "active":
        raise DomainError("COURSE_INACTIVE")
    if s["status"] != "open":
        raise DomainError("SESSION_NOT_OPEN")
    if s["start_at"] <= uow.now:  # 剛好開始也算已開始
        raise DomainError("SESSION_STARTED")
    if repo.has_active_enrollment(uow.session, member_id, session_id):
        raise DomainError("ALREADY_ENROLLED")
    return member_id, s


def _lock_and_check(uow, payer, session_id: int) -> tuple[int, dict]:
    """付款報名：共用檢查之後再確認尚有名額（占用 >= 名額為 `SESSION_FULL`）。prepare 與 apply_paid 共用（同交易內重驗）。"""
    member_id, s = lock_and_check_enrollable(uow, payer, session_id)
    if repo.count_occupied(uow.session, session_id) >= s["seat_limit"]:
        raise DomainError("SESSION_FULL")
    return member_id, s


class EnrollmentSource:
    def prepare(self, uow, payer, target: int) -> Prepared:
        member_id, s = _lock_and_check(uow, payer, target)
        return Prepared(member_id=member_id, amount=member_amount(uow, member_id, s["price"]), item_name=s["course_name"])

    def apply_paid(self, uow, payer, target: int, method: str) -> int:
        member_id, s = _lock_and_check(uow, payer, target)
        new_id = repo.insert_enrollment(
            uow.session, member_id, target, "enrolled", member_amount(uow, member_id, s["price"]), uow.now
        )
        if new_id is None:  # partial unique 為最終防線
            raise DomainError("ALREADY_ENROLLED")
        return new_id

    def lock_for_refund(self, uow, source_id: int) -> int:
        """鎖順序 member → course_session → enrollment；不做本人檢查（呼叫端負責）。回傳報名的 member_id。"""
        e = repo.get_enrollment(uow.session, source_id)
        if e is None or not identity.lock_member(uow, e["member_id"]):
            raise DomainError("NOT_FOUND")
        if repo.get_session_for_enroll(uow.session, e["session_id"], for_update=True) is None:
            raise DomainError("NOT_FOUND")
        locked = repo.get_enrollment(uow.session, source_id, for_update=True)
        if locked is None:
            raise DomainError("NOT_FOUND")
        return locked["member_id"]

    def apply_refunded(self, uow, source_id: int, amount: int) -> None:
        """不改狀態：取消報名（改 `cancelled`）由停課（8.3）與取消報名（8.5）在呼叫退款前完成；這裡只防線——報名須存在且已 `cancelled`。"""
        e = repo.get_enrollment(uow.session, source_id)
        if e is None:
            raise DomainError("NOT_FOUND")
        if e["status"] != "cancelled":
            raise DomainError("ENROLLMENT_NOT_CANCELLABLE")

    def request_refund(self, uow, payer, source_id: int) -> RefundResult:
        """課程退款一律走取消報名（Story 8.5），不經 `POST /payments/refund`。"""
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "source_type", "reason": "報名請改用取消報名"}]})

    def refund_preview(self, uow, payer, source_id: int) -> RefundPreview:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "source_type", "reason": "報名請改用取消報名"}]})
