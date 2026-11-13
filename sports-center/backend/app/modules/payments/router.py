from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request

from app.modules.payments import service
from app.modules.payments.schemas import INT64_MAX, PaymentOut, PaymentPreviewOut, PaymentRequest, SourceType
from app.platform.auth import Principal, require_principal
from app.platform.errors import DomainError, ErrorResponse

router = APIRouter(tags=["payments"])

KEY_MAX = 100
_ERRORS = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：非會員（員工）"},
    404: {"model": ErrorResponse, "description": "NOT_FOUND：來源不存在、未註冊或不屬於本人"},
}


def require_member(principal: Principal = Depends(require_principal)) -> Principal:
    """只有會員可用：依身分分流，不使用權限鍵。"""
    if principal.kind != "member":
        raise DomainError("FORBIDDEN")
    return principal


def _clean_key(raw: str | None) -> str:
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


@router.post(
    "/payments",
    response_model=PaymentOut,
    responses={
        **_ERRORS,
        400: {"model": ErrorResponse, "description": "IDEMPOTENCY_KEY_REQUIRED／VALIDATION_ERROR"},
        409: {"model": ErrorResponse, "description": "ALREADY_PAID／IDEMPOTENCY_KEY_REUSED"},
    },
)
def create_payment(
    body: PaymentRequest,
    request: Request,
    member: Principal = Depends(require_member),
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    """會員線上模擬付款。以 Idempotency-Key 冪等：同 key 同內容回同一筆，同 key 不同內容 409。"""
    key = _clean_key(idempotency_key)
    return service.pay_online(
        request.app.state.engine, request.app.state.clock, member, body.source_type, body.target, body.outcome, key
    )


@router.get("/payments/preview", response_model=PaymentPreviewOut, responses=_ERRORS)
def preview_payment(
    request: Request,
    source_type: SourceType,
    target: Annotated[int, Query(ge=1, le=INT64_MAX)],
    member: Principal = Depends(require_member),
):
    """付款前預覽金額與項目名稱（唯讀）。"""
    p = service.preview(request.app.state.engine, request.app.state.clock, member, source_type, target)
    return PaymentPreviewOut(source_type=source_type, item_name=p.item_name, amount=p.amount)
