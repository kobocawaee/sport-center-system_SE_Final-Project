"""課程報名的付款來源（PayableSource，source_type=enrollment）。不開交易、不 commit。

`target`＝場次 id（付款前沒有來源列；付款後才建立 `enrolled` 報名）；或 `{"enrollment_id": n}`（Story 8.6：
遞補後的 `pending_payment` 報名，付款後把原列改 `enrolled`）。只有會員可報名。
鎖順序 member → course_session（→ enrollment，退款時）；與停課（member → course → session）一致。
"""
from datetime import timedelta

from app.domain.pricing import simple_amount
from app.modules.compliance import public as compliance
from app.modules.courses import repository as repo
from app.modules.identity import public as identity
from app.modules.payments.source import Prepared, RefundPreview, RefundResult
from app.platform.clock import taipei_date
from app.platform.errors import DomainError
from app.platform.ownership import ensure_self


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


def effective_waitlist(uow, s: dict) -> int:
    """有效候補數：未到截止（開始前 > `waitlist_cutoff_hours`）的 `waitlisted`；已到截止者不再保留空位（Story 8.6）。"""
    cutoff = int(uow.rules.get("waitlist_cutoff_hours"))
    if s["start_at"] - uow.now <= timedelta(hours=cutoff):
        return 0
    return repo.count_waitlisted(uow.session, s["id"])


def is_full(uow, s: dict) -> bool:
    """額滿＝占用數＋有效候補數 >= 名額（空位保留給候補，Story 8.6）。"""
    return repo.count_occupied(uow.session, s["id"]) + effective_waitlist(uow, s) >= s["seat_limit"]


def _lock_and_check(uow, payer, session_id: int) -> tuple[int, dict]:
    """付款報名：共用檢查之後再確認尚有名額（占用＋有效候補 >= 名額為 `SESSION_FULL`）。prepare 與 apply_paid 共用（同交易內重驗）。"""
    member_id, s = lock_and_check_enrollable(uow, payer, session_id)
    if is_full(uow, s):
        raise DomainError("SESSION_FULL")
    return member_id, s


def _lock_and_check_pending(uow, payer, enrollment_id: int) -> tuple[dict, dict]:
    """以 `enrollment_id` 付款：他人 404（先於任何鎖）→ 鎖 member → course_session → enrollment → 狀態與期限檢查。
    回傳 (報名列, 場次列)。"""
    if payer.kind != "member":
        raise DomainError("FORBIDDEN")
    peek = repo.get_enrollment(uow.session, enrollment_id)
    if peek is None:
        raise DomainError("NOT_FOUND")
    ensure_self(payer, peek["member_id"])
    if not identity.lock_member(uow, peek["member_id"]):
        raise DomainError("NOT_FOUND")
    s = repo.get_session_for_enroll(uow.session, peek["session_id"], for_update=True)
    e = repo.get_enrollment(uow.session, enrollment_id, for_update=True)
    if s is None or e is None:
        raise DomainError("NOT_FOUND")
    if e["status"] == "enrolled":
        raise DomainError("ALREADY_PAID")
    if e["status"] != "pending_payment":
        raise DomainError("ENROLLMENT_NOT_PAYABLE", {"enrollment_status": e["status"]})
    if e["payment_deadline"] is None or uow.now >= e["payment_deadline"]:  # 剛好等於期限即逾期
        raise DomainError("PAYMENT_DEADLINE_PASSED")
    return e, s


class EnrollmentSource:
    def prepare(self, uow, payer, target: int | dict) -> Prepared:
        if isinstance(target, dict):
            e, s = _lock_and_check_pending(uow, payer, target["enrollment_id"])
            return Prepared(member_id=e["member_id"], amount=e["amount_payable"], item_name=s["course_name"])
        member_id, s = _lock_and_check(uow, payer, target)
        return Prepared(member_id=member_id, amount=member_amount(uow, member_id, s["price"]), item_name=s["course_name"])

    def apply_paid(self, uow, payer, target: int | dict, method: str) -> int:
        if isinstance(target, dict):
            e, _ = _lock_and_check_pending(uow, payer, target["enrollment_id"])  # 同交易內重驗
            repo.mark_enrolled(uow.session, e["id"])
            return e["id"]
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
