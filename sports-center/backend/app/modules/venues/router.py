from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request

from app.modules.venues import service
from app.modules.venues.schemas import UsageMode, VenueCreate, VenueOut, VenueUpdate
from app.platform.auth import Principal, require_principal
from app.platform.errors import DomainError, ErrorResponse
from app.platform.permissions import allows, require

router = APIRouter(prefix="/venues", tags=["venues"])

_AUTH = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：無 manage_venue 權限"},
}
_TRUE = {"true", "1", "yes", "on", "t", "y"}  # 與 pydantic bool 解析一致


def venue_list_principal(request: Request, principal: Principal = Depends(require_principal)) -> Principal:
    """列表的身分檢查：帶 include_inactive=true 須具 manage_venue，否則 403。
    作為 dependency 先於查詢參數的格式驗證，無權者無論帶什麼其他參數都先得 403（Story 3.3 原則）；
    直接讀原始字串，不經型別驗證。只用既有權限鍵，不新增 require_any。"""
    raw = request.query_params.get("include_inactive")
    if raw is not None and raw.strip().lower() in _TRUE and not allows(principal, "manage_venue"):
        raise DomainError("FORBIDDEN")
    return principal


@router.get(
    "",
    response_model=list[VenueOut],
    responses={
        401: _AUTH[401],
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：篩選參數格式不正確"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：非 manage_venue 者帶 include_inactive=true"},
    },
)
def list_venues(
    request: Request,
    _: Principal = Depends(venue_list_principal),
    usage_mode: UsageMode | None = None,
    venue_type: Annotated[str | None, Query(max_length=100, pattern=r"^[^\x00]*$")] = None,
    include_inactive: Annotated[bool, Query(description="回全部狀態；僅 manage_venue（系統管理員）可用")] = False,
):
    """已登入者：只回開放中的場地。`include_inactive=true` 僅系統管理員，回開放／維修中／停用。
    既有場地類型由本端點回傳的 `venue_type` 去重取得（已正規化）。"""
    return service.list_venues(
        request.app.state.engine, request.app.state.clock,
        include_inactive=include_inactive, usage_mode=usage_mode, venue_type=venue_type,
    )


@router.post(
    "",
    status_code=201,
    response_model=VenueOut,
    responses={**_AUTH, 400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：欄位缺漏或格式不正確"}},
)
def create_venue(body: VenueCreate, request: Request, _: Principal = Depends(require("manage_venue"))):
    """新增場地（`venue_type` 存入前 NFKC＋trim 正規化）。"""
    return service.create_venue(request.app.state.engine, request.app.state.clock, body)


@router.patch(
    "/{venue_id}",
    response_model=VenueOut,
    responses={
        **_AUTH,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：含不接受的欄位、格式錯誤或開閉館時間順序不正確"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：場地不存在"},
        409: {"model": ErrorResponse, "description": "VENUE_HAS_FUTURE_RESERVATIONS：改為維修中／停用但有未來預約，須確認（details 附最新清單與退款總額）"},
    },
)
def update_venue(
    venue_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    body: VenueUpdate,
    request: Request,
    principal: Principal = Depends(require("manage_venue")),
):
    """修改欄位或切換狀態（開放／維修中／停用）。改維修中／停用時若有未來待繳費或已確認預約：
    未帶 `confirm=true`（或帶的 `seen_reservations` 與實際不同）回 409 並列出最新清單；
    帶 `confirm=true` 則同一交易取消、已確認者全額退款、通知會員（Story 6.4）。"""
    return service.update_venue(request.app.state.engine, request.app.state.clock, principal, venue_id, body)
