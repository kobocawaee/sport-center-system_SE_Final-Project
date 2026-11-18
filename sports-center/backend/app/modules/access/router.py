from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Query, Request

from app.modules.access import service
from app.modules.access.schemas import (
    CounterSaleOut,
    MemberTicketOut,
    MyEntryOut,
    CounterSaleRequest,
    EntryScanOut,
    ExitScanOut,
    OccupancyOut,
    EntryScanRequest,
    TicketQuoteOut,
    TicketStatus,
    TicketTypeCreate,
    TicketTypeOut,
    TicketTypeUpdate,
)
from app.modules.payments.service import clean_idempotency_key
from app.platform.auth import Principal, require_principal
from app.platform.errors import DomainError, ErrorResponse
from app.platform.permissions import allows, require

router = APIRouter(prefix="/ticket-types", tags=["ticket-types"])
counter_router = APIRouter(prefix="/counter/tickets", tags=["counter"])
entry_router = APIRouter(prefix="/venues", tags=["entry"])
member_tickets_router = APIRouter(prefix="/member-tickets", tags=["member-tickets"])
my_entries_router = APIRouter(prefix="/entries", tags=["entry"])
counter_members_router = APIRouter(prefix="/counter/members", tags=["counter"])

_AUTH = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：無 manage_ticket_type 權限"},
}


def ticket_type_list_principal(request: Request, principal: Principal = Depends(require_principal)) -> Principal:
    """列表的身分檢查：只有 `status=active`（原始字串）任何已登入者可用；不帶或其他值須具 manage_ticket_type，否則 403。
    作為 dependency 先於查詢參數的格式驗證（無權者無論帶什麼參數都先得 403）；只用既有權限鍵。"""
    if request.query_params.get("status") != "active" and not allows(principal, "manage_ticket_type"):
        raise DomainError("FORBIDDEN")
    return principal


@router.get(
    "",
    response_model=list[TicketTypeOut],
    responses={
        401: _AUTH[401],
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：status 格式不正確"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：非 manage_ticket_type 者未帶 status=active"},
    },
)
def list_ticket_types(
    request: Request,
    _: Principal = Depends(ticket_type_list_principal),
    status: TicketStatus | None = None,
):
    """`status=active`：已登入者可用，只回上架票種。不帶 status 回全部、`status=inactive` 回下架，僅營運主管。"""
    return service.list_ticket_types(request.app.state.engine, request.app.state.clock, status=status)


@router.post(
    "",
    status_code=201,
    response_model=TicketTypeOut,
    responses={
        **_AUTH,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：欄位缺漏、格式不正確或場地不存在"},
        422: {"model": ErrorResponse, "description": "TICKET_VENUE_NOT_ENTRY：場地不是入場制"},
    },
)
def create_ticket_type(body: TicketTypeCreate, request: Request, _: Principal = Depends(require("manage_ticket_type"))):
    """新增票種（上架狀態）。"""
    return service.create_ticket_type(request.app.state.engine, request.app.state.clock, body)


@router.patch(
    "/{ticket_type_id}",
    response_model=TicketTypeOut,
    responses={
        **_AUTH,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：欄位格式不正確、次數與類型不符或場地不存在"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：票種不存在"},
        422: {"model": ErrorResponse, "description": "TICKET_VENUE_NOT_ENTRY：場地不是入場制"},
    },
)
def update_ticket_type(
    ticket_type_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    body: TicketTypeUpdate,
    request: Request,
    _: Principal = Depends(require("manage_ticket_type")),
):
    """修改欄位或上下架（`status`）。不刪除票種。"""
    return service.update_ticket_type(request.app.state.engine, request.app.state.clock, ticket_type_id, body)


_COUNTER_ERRORS = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：無 sell_ticket 權限（僅工作人員）"},
    404: {"model": ErrorResponse, "description": "NOT_FOUND：會員編號或票種不存在（請先代為註冊）"},
    422: {"model": ErrorResponse, "description": "TICKET_TYPE_UNAVAILABLE：票種已下架"},
}


@counter_router.get(
    "/quote",
    response_model=TicketQuoteOut,
    responses={**_COUNTER_ERRORS, 400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：參數缺漏或格式不正確"}},
)
def quote_ticket(
    request: Request,
    member_no: Annotated[str, Query(min_length=1, max_length=64)],
    ticket_type_id: Annotated[int, Query(ge=1, le=2**63 - 1)],
    staff: Principal = Depends(require("sell_ticket")),
):
    """櫃台售票前的唯讀報價（會員姓名、身分別、折後金額）；金額與線上購買同一套計算。"""
    return service.quote_counter_ticket(request.app.state.engine, request.app.state.clock, staff, member_no, ticket_type_id)


@counter_router.post(
    "",
    response_model=CounterSaleOut,
    responses={
        **_COUNTER_ERRORS,
        400: {"model": ErrorResponse, "description": "IDEMPOTENCY_KEY_REQUIRED／VALIDATION_ERROR"},
        409: {"model": ErrorResponse, "description": "ALREADY_PAID／IDEMPOTENCY_KEY_REUSED"},
    },
)
def sell_ticket(
    body: CounterSaleRequest,
    request: Request,
    staff: Principal = Depends(require("sell_ticket")),
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    """櫃台售票並現場收款（method=counter，記錄經手員工）。同 Idempotency-Key 同內容回放同一筆。"""
    key = clean_idempotency_key(idempotency_key)
    return service.sell_counter_ticket(
        request.app.state.engine, request.app.state.clock, staff, body.member_no, body.ticket_type_id, key
    )


@entry_router.get("/occupancy", response_model=list[OccupancyOut])
def list_occupancy(request: Request):
    """各開放中入場制場地的即時在場人數。公開、免登入；每次現算，不設快取。"""
    return service.list_occupancy(request.app.state.engine, request.app.state.clock)


@entry_router.post(
    "/{venue_id}/entry-scan",
    status_code=201,
    response_model=EntryScanOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 entry_scan 權限（僅工作人員）"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：會員編號不存在，或場地不存在／非入場制"},
        409: {"model": ErrorResponse, "description": "ALREADY_INSIDE：會員已在場內／VENUE_FULL：在場人數已達容量（details：current、capacity）"},
        422: {
            "model": ErrorResponse,
            "description": "VENUE_CLOSED（details：reason、open_time、close_time）／NO_VALID_TICKET／TICKET_EXPIRED／TICKET_EXHAUSTED",
        },
    },
)
def entry_scan(
    venue_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    body: EntryScanRequest,
    request: Request,
    _: Principal = Depends(require("entry_scan")),
):
    """刷卡入場：驗證會員、場地開放、不在場內，再選票扣次並建立入場紀錄；任何拒絕整筆回滾。"""
    return service.entry_scan(request.app.state.engine, request.app.state.clock, body.member_no, venue_id)


@entry_router.post(
    "/{venue_id}/exit-scan",
    response_model=ExitScanOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 entry_scan 權限（僅工作人員）"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：會員編號不存在，或場地不存在／非入場制／NO_ENTRY_RECORD：查無在場紀錄"},
    },
)
def exit_scan(
    venue_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    body: EntryScanRequest,
    request: Request,
    _: Principal = Depends(require("entry_scan")),
):
    """刷卡離場：補登離場時間並依時數加扣次數（月票不扣；不足扣到 0 並回報還差幾小時；不退次數）。
    不檢查開放時間與場地狀態。"""
    return service.exit_scan(request.app.state.engine, request.app.state.clock, body.member_no, venue_id)


@member_tickets_router.get(
    "/me",
    response_model=list[MemberTicketOut],
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：非會員"},
    },
)
def list_my_tickets(request: Request, member: Principal = Depends(require("buy_ticket"))):
    """本人的全部票券。狀態於讀取時依台北今日判定；有效者在前（到期日由近到遠），其餘在後（到期日由新到舊）。"""
    return service.list_my_tickets(request.app.state.engine, request.app.state.clock, member)


@my_entries_router.get(
    "/me",
    response_model=list[MyEntryOut],
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：limit 超出 1～50"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：非會員"},
    },
)
def list_my_entries(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    member: Principal = Depends(require("buy_ticket")),
):
    """本人最近的入場紀錄（入場時間遞減），預設 10 筆。"""
    return service.list_my_entries(request.app.state.engine, request.app.state.clock, member, limit)


@counter_members_router.get(
    "/{member_no}/tickets",
    response_model=list[MemberTicketOut],
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 maintain_member 權限"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：會員編號不存在"},
    },
)
def list_member_active_tickets(
    request: Request,
    member_no: Annotated[str, Path(min_length=1, max_length=64)],
    _: Principal = Depends(require("maintain_member")),
):
    """會員查詢卡片用：只回該會員狀態為有效的票券（Story 5.10；Epic 6.3 代辦退費沿用）。"""
    return service.list_member_active_tickets(request.app.state.engine, request.app.state.clock, member_no)
