from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request

from app.modules.access import service
from app.modules.access.schemas import TicketStatus, TicketTypeCreate, TicketTypeOut, TicketTypeUpdate
from app.platform.auth import Principal, require_principal
from app.platform.errors import DomainError, ErrorResponse
from app.platform.permissions import allows, require

router = APIRouter(prefix="/ticket-types", tags=["ticket-types"])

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
