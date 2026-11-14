from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request

from app.modules.booking import service
from app.modules.booking.schemas import CategoryDiscountOut, CheckinCandidatesOut, CheckinOut, CategoryDiscountSet, MyReservationOut, ReservationStatus, PriceRuleCreate, PriceRuleOut, ReservationCreate, ReservationOut, SlotsOut
from app.platform.auth import Principal
from app.platform.errors import ErrorResponse
from app.platform.permissions import require

router = APIRouter(tags=["pricing"])

_AUTH = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：無 manage_price 權限"},
}
_VALIDATION = {400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：欄位缺漏或格式不正確"}}


@router.get("/price-rules", response_model=list[PriceRuleOut], responses={**_AUTH, **_VALIDATION})
def list_price_rules(
    request: Request,
    _: Principal = Depends(require("manage_price")),
    venue_id: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
):
    """價格規則，依場地、時段類型、生效日新到舊；每筆附 state（current／scheduled／superseded，以台北今天判定）。"""
    return service.list_price_rules(request.app.state.engine, request.app.state.clock, venue_id)


@router.post(
    "/price-rules",
    status_code=201,
    response_model=PriceRuleOut,
    responses={
        **_AUTH,
        **_VALIDATION,
        404: {"model": ErrorResponse, "description": "NOT_FOUND：場地不存在"},
        409: {"model": ErrorResponse, "description": "PRICE_RULE_EXISTS：同場地、時段類型、生效日已有規則"},
    },
)
def create_price_rule(body: PriceRuleCreate, request: Request, _: Principal = Depends(require("manage_price"))):
    """新增價格規則（不提供修改／刪除；更正價格請以新的生效日新增）。"""
    return service.create_price_rule(request.app.state.engine, request.app.state.clock, body)


@router.get("/category-discounts", response_model=list[CategoryDiscountOut], responses=_AUTH)
def list_category_discounts(request: Request, _: Principal = Depends(require("manage_price"))):
    """全部身分別折扣紀錄，每筆附 state。"""
    return service.list_category_discounts(request.app.state.engine, request.app.state.clock)


@router.put(
    "/category-discounts",
    response_model=CategoryDiscountOut,
    responses={
        **_AUTH,
        **_VALIDATION,
        422: {"model": ErrorResponse, "description": "PAST_EFFECTIVE_DATE：生效日早於今天"},
    },
)
def set_category_discount(body: CategoryDiscountSet, request: Request, _: Principal = Depends(require("manage_price"))):
    """設定身分別折扣；同身分別、同生效日已有紀錄則覆寫比例。只影響之後建立的交易。"""
    return service.set_category_discount(request.app.state.engine, request.app.state.clock, body)


@router.get(
    "/venues/{venue_id}/slots",
    response_model=SlotsOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 reserve 權限（僅會員）"},
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：use_date 缺漏或格式不正確"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：場地不存在、非開放中或非預約制"},
        422: {"model": ErrorResponse, "description": "OUT_OF_WINDOW：使用日不在預約窗口內（今天至第 N 天）"},
    },
)
def list_slots(
    venue_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    use_date: date,
    request: Request,
    principal: Principal = Depends(require("reserve")),
):
    """該場地該使用日每小時格的狀態（available／booked／closed）、本人折後金額，
    以及本人同使用日、同場地類型的已預約小時與每日上限（供前端即時警示；後端仍為最終裁決）。"""
    return service.list_slots(request.app.state.engine, request.app.state.clock, principal.id, venue_id, use_date)


@router.post(
    "/reservations",
    status_code=201,
    response_model=ReservationOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 reserve 權限（僅會員）"},
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：欄位缺漏或格式不正確"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：場地不存在"},
        409: {"model": ErrorResponse, "description": "RESERVATION_OVERLAP：該時段已被預約"},
        422: {
            "model": ErrorResponse,
            "description": "VENUE_NOT_RESERVABLE／VENUE_CLOSED／INVALID_SLOT／OUTSIDE_OPENING_HOURS／"
            "OUT_OF_WINDOW／SLOT_IN_PAST／NO_PRICE_RULE：規則檢查依序，第一個失敗者決定錯誤",
        },
    },
)
def create_reservation(body: ReservationCreate, request: Request, principal: Principal = Depends(require("reserve"))):
    """預約場地：一筆預約＝一段連續整點時段。建立後為待繳費，回應含繳費期限與伺服器現在時間。"""
    return service.create_reservation(request.app.state.engine, request.app.state.clock, principal.id, body)


@router.get(
    "/reservations/me",
    response_model=list[MyReservationOut],
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 reserve 權限（僅會員）"},
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：status 不是預約狀態值"},
    },
)
def list_my_reservations(
    request: Request,
    principal: Principal = Depends(require("reserve")),
    status: ReservationStatus | None = None,
):
    """本人的場地預約，依使用日由新到舊；可用 status 篩選。待繳費列附 payment_deadline 與 server_now。"""
    return service.list_my_reservations(request.app.state.engine, request.app.state.clock, principal.id, status)


_STAFF_AUTH = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：無 venue_checkin 權限（僅工作人員）"},
}


@router.get(
    "/counter/checkin-candidates",
    response_model=CheckinCandidatesOut,
    responses={
        **_STAFF_AUTH,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：member_no 缺漏或過長"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：會員編號不存在／NO_CHECKIN_CANDIDATE：查無可點交的場地預約"},
    },
)
def list_checkin_candidates(
    member_no: Annotated[str, Query(min_length=1, max_length=64)],
    request: Request,
    _: Principal = Depends(require("venue_checkin")),
):
    """會員當日已確認的場地預約及是否在可點交時間內。"""
    return service.list_checkin_candidates(request.app.state.engine, request.app.state.clock, member_no)


@router.post(
    "/reservations/{reservation_id}/check-in",
    response_model=CheckinOut,
    responses={
        **_STAFF_AUTH,
        404: {"model": ErrorResponse, "description": "NOT_FOUND：預約不存在"},
        422: {
            "model": ErrorResponse,
            "description": "RESERVATION_NOT_CONFIRMED（details.reservation_status）／"
            "CHECKIN_WINDOW_CLOSED（details.window_start、window_end、reason）",
        },
    },
)
def check_in(
    reservation_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    request: Request,
    _: Principal = Depends(require("venue_checkin")),
):
    """場地點交：已確認的預約在開始前後各 N 分鐘內改為使用中。"""
    return service.check_in(request.app.state.engine, request.app.state.clock, reservation_id)
