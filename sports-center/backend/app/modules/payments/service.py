"""付款核心：唯一的 payment 寫入點。不開交易、不 commit，由呼叫端的 uow 決定。"""
import hashlib
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.modules.payments import repository
from app.modules.payments.source import Prepared, get_source
from app.platform.auth import Principal
from app.platform.clock import TAIPEI
from app.platform.errors import DomainError
from app.platform.ownership import ensure_self
from app.platform.permissions import allows
from app.platform.uow import open_uow

SOURCE_UNIQUE_INDEX = "uq_payment_source_payment"
KEY_UNIQUE_INDEX = "uq_payment_member_key"
CONFLICT_INDEXES = (SOURCE_UNIQUE_INDEX, KEY_UNIQUE_INDEX)
METHODS = ("online_sim", "counter")
KEY_MAX = 100
# 先到者已提交時，後到者在 prepare 就可能看到「已付／已報名」；同 key 時回放第一次的結果，否則原樣拋出
REPLAYABLE_CODES = ("ALREADY_PAID", "ALREADY_ENROLLED")


def clean_idempotency_key(raw: str | None) -> str:
    """Idempotency-Key 標頭驗證（線上付款與櫃台售票共用）。"""
    if raw is None:
        raise DomainError("IDEMPOTENCY_KEY_REQUIRED")
    key = raw.strip()
    if not key:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "Idempotency-Key", "reason": "不可為空白"}]})
    if len(key) > KEY_MAX:
        raise DomainError(
            "VALIDATION_ERROR", {"fields": [{"field": "Idempotency-Key", "reason": f"長度不可超過 {KEY_MAX} 字元"}]}
        )
    return key


def pay(
    uow,
    payer: Principal,
    source_type: str,
    target: Any,
    method: str,
    idempotency_key: str,
    request_hash: str | None = None,
) -> int:
    """回傳 payment id。

    `apply_paid` 與 INSERT 包在同一個 savepoint：任一失敗，來源的寫入一併回滾，
    即使呼叫端接住例外後繼續使用同一個交易也不會留下半套狀態。
    """
    if method not in METHODS:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "method", "reason": "不支援的付款方式"}]})
    source = get_source(source_type)
    prepared = source.prepare(uow, payer, target)
    if method == "online_sim":
        ensure_self(payer, prepared.member_id)  # 他人 404
        staff_id = None
    else:
        if payer.kind != "staff":  # 櫃台代付只有員工可做，不可跳過本人檢查
            raise DomainError("FORBIDDEN")
        staff_id = payer.id
    try:
        with uow.session.begin_nested():
            source_id = source.apply_paid(uow, payer, target, method)
            return repository.insert_payment(
                uow.session,
                member_id=prepared.member_id,
                source_type=source_type,
                source_id=source_id,
                amount=prepared.amount,
                type_="payment",
                method=method,
                staff_id=staff_id,
                idempotency_key=idempotency_key,
                created_at=uow.now,
                request_hash=request_hash,
            )
    except IntegrityError as e:
        if getattr(getattr(e.orig, "diag", None), "constraint_name", None) in CONFLICT_INDEXES:
            raise DomainError("ALREADY_PAID") from e
        raise


def refund(uow, actor: Principal, source_type: str, source_id: int, amount: int) -> int:
    """退款：新增 `type='refund'` 列並呼叫來源的 `apply_refunded`，回傳退款列 id。

    順序：金額檢查 → `lock_for_refund`（鎖來源，之後的加總才看得到先前已提交的退款）→ 加總 → 上限檢查。
    退款列與 `apply_refunded` 在同一個 savepoint，任一失敗整筆回滾。
    權限檢查（本人／員工）由呼叫端負責；來源欄位與 `method` 沿用原付款，`staff_id` 只在員工操作時記錄。
    """
    if amount <= 0:
        raise DomainError("INVALID_REFUND_AMOUNT")
    source = get_source(source_type)
    source.lock_for_refund(uow, source_id)
    totals = repository.refund_totals(uow.session, source_type, source_id)
    if totals["paid_count"] == 0:
        raise DomainError("NO_PAYMENT_TO_REFUND")
    if totals["refunded"] + amount > totals["paid"]:
        raise DomainError("REFUND_EXCEEDS_PAYMENT")
    with uow.session.begin_nested():
        refund_id = repository.insert_payment(
            uow.session,
            member_id=totals["member_id"],
            source_type=source_type,
            source_id=source_id,
            amount=amount,
            type_="refund",
            method=totals["method"],
            staff_id=actor.id if actor.kind == "staff" else None,
            idempotency_key=None,
            created_at=uow.now,
        )
        source.apply_refunded(uow, source_id, amount)
        return refund_id


# ---- 會員線上模擬付款的入口（Router 直接呼叫，自己開交易）----


@dataclass(frozen=True)
class PaymentResult:
    result: str  # paid | failed
    payment_id: int | None
    amount: int
    item_name: str


def request_hash(source_type: str, target: int | dict) -> str:
    """沒帶 `enrollment_id` 時維持 `{source_type}:{target}`（既有冪等重放不受影響）；帶 `enrollment_id` 才用不同字串。"""
    if isinstance(target, dict):
        return hashlib.sha256(f"{source_type}:enrollment_id={target['enrollment_id']}".encode()).hexdigest()
    return hashlib.sha256(f"{source_type}:{target}".encode()).hexdigest()


def preview(engine, clock, member: Principal, source_type: str, target: int) -> Prepared:
    """唯讀：回傳金額與項目名稱；他人的來源 404。"""
    with open_uow(engine, clock) as uow:
        prepared = get_source(source_type).prepare(uow, member, target)
        ensure_self(member, prepared.member_id)
        return prepared


def _replay(uow, member: Principal, row, source_type: str, target: int) -> PaymentResult:
    """同 key 的既有付款列：內容相同回同一筆，不同則 IDEMPOTENCY_KEY_REUSED。"""
    if row["request_hash"] != request_hash(source_type, target):
        raise DomainError("IDEMPOTENCY_KEY_REUSED")
    try:
        item_name = get_source(source_type).prepare(uow, member, target).item_name
    except DomainError:  # 來源已進入不可再準備的狀態時，項目名稱留空（金額取自帳本）
        item_name = ""
    return PaymentResult("paid", row["id"], row["amount"], item_name)


def _find_replay(engine, clock, member: Principal, key: str, source_type: str, target: int) -> PaymentResult | None:
    with open_uow(engine, clock) as uow:
        row = repository.find_by_key(uow.session, member.id, key)
        return _replay(uow, member, row, source_type, target) if row else None


def pay_online(
    engine, clock, member: Principal, source_type: str, target: int, outcome: str, idempotency_key: str
) -> PaymentResult:
    if outcome == "failure":  # 不寫列、不改來源、不佔用 key
        prepared = preview(engine, clock, member, source_type, target)
        return PaymentResult("failed", None, prepared.amount, prepared.item_name)
    replay = _find_replay(engine, clock, member, idempotency_key, source_type, target)
    if replay:
        return replay
    try:
        with open_uow(engine, clock) as uow:
            prepared = get_source(source_type).prepare(uow, member, target)  # 付款前取（付款後來源狀態已變）
            payment_id = pay(
                uow, member, source_type, target, "online_sim", idempotency_key,
                request_hash=request_hash(source_type, target),
            )
            return PaymentResult("paid", payment_id, prepared.amount, prepared.item_name)
    except DomainError as e:
        if e.code not in REPLAYABLE_CODES:
            raise
        first_error = e
    # 並發同 key：對方已提交。回滾後以新 uow 重查，找到同 key 列就走回放／衝突判斷，否則維持 ALREADY_PAID
    replay = _find_replay(engine, clock, member, idempotency_key, source_type, target)
    if replay:
        return replay
    raise first_error


def _find_counter_replay(engine, clock, staff: Principal, member_id: int, key: str, source_type: str, target) -> PaymentResult | None:
    with open_uow(engine, clock) as uow:
        row = repository.find_by_key(uow.session, member_id, key)
        return _replay(uow, staff, row, source_type, target) if row else None


def pay_counter(
    engine, clock, staff: Principal, source_type: str, target: Any, member_id: int, idempotency_key: str
) -> PaymentResult:
    """櫃台代付（Story 5.4）：呼叫端（路由）須已檢查 sell_ticket。冪等鍵以（被服務會員，key）為準，其餘同 pay_online。"""
    replay = _find_counter_replay(engine, clock, staff, member_id, idempotency_key, source_type, target)
    if replay:
        return replay
    try:
        with open_uow(engine, clock) as uow:
            prepared = get_source(source_type).prepare(uow, staff, target)
            payment_id = pay(
                uow, staff, source_type, target, "counter", idempotency_key,
                request_hash=request_hash(source_type, target),
            )
            return PaymentResult("paid", payment_id, prepared.amount, prepared.item_name)
    except DomainError as e:
        if e.code != "ALREADY_PAID":
            raise
    replay = _find_counter_replay(engine, clock, staff, member_id, idempotency_key, source_type, target)
    if replay:
        return replay
    raise DomainError("ALREADY_PAID")


def _taipei_day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=TAIPEI)


def list_payments(
    engine,
    clock,
    principal: Principal,
    *,
    member: str | None,
    date_from: date | None,
    date_to: date | None,
    source_type: str | None,
    limit: int,
    offset: int,
) -> dict:
    """付款紀錄查詢（唯讀）。依身分分流，只用 permissions.allows()，不另寫角色對照。

    - view_all_payments：全部，可用 member／日期／來源類型篩選
    - view_own_payments：自動限定本人；member 不是自己的編號（含他人、不存在）一律 403
    - 兩者皆無：403
    日期以台北日期為界、含當天：[date_from 00:00:00, date_to+1 00:00:00)。
    """
    see_all = allows(principal, "view_all_payments")
    if not see_all and not allows(principal, "view_own_payments"):
        raise DomainError("FORBIDDEN")
    if date_from and date_to and date_from > date_to:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "date_from", "reason": "起日不可晚於迄日"}]})
    start = _taipei_day_start(date_from) if date_from else None
    end = _taipei_day_start(date_to + timedelta(days=1)) if date_to else None
    with open_uow(engine, clock) as uow:
        member_id = None
        member_no = member
        if not see_all:
            member_id = principal.id
            if member is not None and member != repository.member_no_of(uow.session, principal.id):
                raise DomainError("FORBIDDEN")
            member_no = None
        items, total = repository.list_payments(
            uow.session,
            member_id=member_id,
            member_no=member_no,
            source_type=source_type,
            start=start,
            end=end,
            limit=limit,
            offset=offset,
        )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


# 各來源類型的退費/取消權限鍵（只列既有鍵）：具其中任一把才可操作該類型；路由閘門（payments/router）由此推導，不另寫一份
REFUND_KEYS = {
    "reservation": ("reserve", "cancel_reservation_for_member"),
    "member_ticket": ("request_refund", "refund_ticket_for_member"),
}


def _check_refund_keys(principal: Principal, source_type: str) -> None:
    """依 source_type 檢查對應的權限鍵（路由已擋掉四鍵皆無者）；不符 403，不支援的類型 400。"""
    keys = REFUND_KEYS.get(source_type)
    if keys is None:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "source_type", "reason": "不支援的來源類型"}]})
    if not any(allows(principal, k) for k in keys):
        raise DomainError("FORBIDDEN")


def refund_preview(engine, clock, principal: Principal, source_type: str, target: int):
    """退款試算（唯讀，Story 6.2、6.3）：路由已擋掉四個鍵皆無者；這裡依 source_type 再查對應的鍵。

    預約：具 cancel_reservation_for_member 者可看任何人的，其餘（會員）只能看本人的，他人 404。
    票券：本人檢查在來源內（會員非本人 404，先於能不能退的判斷）。不寫入任何資料。
    """
    _check_refund_keys(principal, source_type)
    with open_uow(engine, clock) as uow:
        preview = get_source(source_type).refund_preview(uow, principal, target)
        if source_type == "reservation" and not allows(principal, "cancel_reservation_for_member"):
            ensure_self(principal, preview.member_id)
        return preview


def request_refund(engine, clock, principal: Principal, source_type: str, target: int):
    """申請退費（Story 6.3，目前只有 member_ticket）：單一交易，由來源負責本人檢查、鎖、資格與金額，再呼叫 `refund`。"""
    _check_refund_keys(principal, source_type)
    if source_type != "member_ticket":  # 預約退款一律走 6.2 的取消預約
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "source_type", "reason": "只接受 member_ticket"}]})
    with open_uow(engine, clock) as uow:
        return get_source(source_type).request_refund(uow, principal, target)
