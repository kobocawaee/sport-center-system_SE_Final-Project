"""付款核心：唯一的 payment 寫入點。不開交易、不 commit，由呼叫端的 uow 決定。"""
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.modules.payments import repository
from app.modules.payments.source import get_source
from app.platform.auth import Principal
from app.platform.errors import DomainError
from app.platform.ownership import ensure_self

SOURCE_UNIQUE_INDEX = "uq_payment_source_payment"
METHODS = ("online_sim", "counter")


def pay(uow, payer: Principal, source_type: str, target: Any, method: str, idempotency_key: str) -> int:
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
            )
    except IntegrityError as e:
        if getattr(getattr(e.orig, "diag", None), "constraint_name", None) == SOURCE_UNIQUE_INDEX:
            raise DomainError("ALREADY_PAID") from e
        raise


def refund(uow, actor: Principal, source_type: str, source_id: int, amount: int) -> None:
    """退款：介面簽章固定，Story 6.1 實作。"""
    raise NotImplementedError("Story 6.1 實作")
