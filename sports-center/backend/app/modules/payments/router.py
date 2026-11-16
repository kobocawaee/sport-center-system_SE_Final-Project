from datetime import date
from typing import Literal
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request

from app.modules.payments import service
from app.modules.payments.schemas import INT64_MAX, PaymentListOut, PaymentOut, PaymentPreviewOut, PaymentRequest, RefundPreviewOut, SourceType
from app.platform.auth import Principal, require_principal
from app.platform.errors import DomainError, ErrorResponse
from app.platform.permissions import allows

router = APIRouter(tags=["payments"])

# 查詢日期的合理範圍；超出回 400（避免 date_to + 1 天溢位或超出資料庫時間範圍而回 500）
DATE_MIN = date(2000, 1, 1)
DATE_MAX = date(2100, 12, 31)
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


def require_payment_viewer(principal: Principal = Depends(require_principal)) -> Principal:
    """查詢付款的身分檢查：具 view_all_payments 或 view_own_payments 才放行，否則 403。
    作為 dependency 先於查詢參數的格式驗證，使無權者無論帶什麼參數一律 403（Service 層仍以 allows() 分流）。
    只用既有權限鍵，不新增 require_any。"""
    if not (allows(principal, "view_all_payments") or allows(principal, "view_own_payments")):
        raise DomainError("FORBIDDEN")
    return principal


@router.get(
    "/payments",
    response_model=PaymentListOut,
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：篩選參數格式錯誤、日期超出 2000-01-01～2100-12-31 或起日晚於迄日"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：教練／系統管理員，或會員指定他人的 member"},
    },
)
def list_payments(
    request: Request,
    principal: Principal = Depends(require_payment_viewer),
    member: Annotated[str | None, Query(pattern=r"^M[0-9]{6}$", description="會員編號（member_no）")] = None,
    date_from: Annotated[date | None, Query(ge=DATE_MIN, le=DATE_MAX, description="起日（台北日期，含當天），2000-01-01～2100-12-31")] = None,
    date_to: Annotated[date | None, Query(ge=DATE_MIN, le=DATE_MAX, description="迄日（台北日期，含當天），2000-01-01～2100-12-31")] = None,
    source_type: SourceType | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
):
    """付款紀錄查詢：具 view_all_payments 看全部並可篩選；會員只看本人（帶他人 member 回 403）；其他身分 403。
    不掛權限鍵（一個端點不掛多個權限鍵）：先由 require_payment_viewer 擋無權者（403 先於參數驗證），再於 Service 層用 allows() 分流。
    結果依時間新到舊，分頁。"""
    return service.list_payments(
        request.app.state.engine, request.app.state.clock, principal,
        member=member, date_from=date_from, date_to=date_to, source_type=source_type, limit=limit, offset=offset,
    )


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
    key = service.clean_idempotency_key(idempotency_key)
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


def require_refund_previewer(principal: Principal = Depends(require_principal)) -> Principal:
    """退款試算的身分檢查：具 reserve 或 cancel_reservation_for_member 才放行，否則 403（先於參數驗證）。
    Story 6.3 會再納入 request_refund／refund_ticket_for_member。只用既有權限鍵。"""
    if not (allows(principal, "reserve") or allows(principal, "cancel_reservation_for_member")):
        raise DomainError("FORBIDDEN")
    return principal


@router.get(
    "/payments/refund-preview",
    response_model=RefundPreviewOut,
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：source_type 目前只接受 reservation（member_ticket 於 Story 6.3 加入）"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：教練、營運主管、系統管理員"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：預約不存在，或會員查詢他人的預約"},
        422: {"model": ErrorResponse, "description": "RESERVATION_NOT_CANCELLABLE／CANCEL_AFTER_START：該預約已無法取消"},
    },
)
def refund_preview(
    request: Request,
    source_type: Literal["reservation"],
    target: Annotated[int, Query(ge=1, le=INT64_MAX)],
    principal: Principal = Depends(require_refund_previewer),
):
    """取消預約前的退款試算：回可退金額與計算依據，不寫入任何資料、不需 Idempotency-Key。
    會員只能試算本人的預約（他人 404）；具 cancel_reservation_for_member 的工作人員可試算任何人的。"""
    p = service.refund_preview(request.app.state.engine, request.app.state.clock, principal, source_type, target)
    return RefundPreviewOut(
        source_type=source_type,
        item_name=p.item_name,
        paid_amount=p.paid_amount,
        refundable_amount=p.refundable_amount,
        basis=p.basis,
        refund_deadline=p.refund_deadline,
    )
