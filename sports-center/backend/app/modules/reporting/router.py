from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.modules.reporting import service
from app.modules.reporting.schemas import FillRateOut, OccupancyVenueOut, RevenueOut, UtilizationOut
from app.platform.auth import Principal
from app.platform.errors import ErrorResponse
from app.platform.permissions import require

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

# 查詢日期的合理範圍；超出回 400（與付款查詢一致）
DATE_MIN = date(2000, 1, 1)
DATE_MAX = date(2100, 12, 31)
_ERRORS = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：無 view_dashboard 權限"},
}
_STAT_ERRORS = {**_ERRORS, 400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：期間格式不正確或起日晚於迄日"}}
_FROM = Annotated[date | None, Query(alias="from", ge=DATE_MIN, le=DATE_MAX, description="起日（台北日期，含），預設本月月初")]
_TO = Annotated[date | None, Query(alias="to", ge=DATE_MIN, le=DATE_MAX, description="迄日（台北日期，含），預設本月月底")]


@router.get("/occupancy", response_model=list[OccupancyVenueOut], responses=_ERRORS)
def dashboard_occupancy(request: Request, _: Principal = Depends(require("view_dashboard"))):
    """各開放中入場制場地的即時在場人數與容量（與 `GET /venues/occupancy` 同源）。"""
    return service.occupancy(request.app.state.engine, request.app.state.clock)


@router.get("/utilization", response_model=UtilizationOut, responses=_STAT_ERRORS)
def dashboard_utilization(
    request: Request, date_from: _FROM = None, date_to: _TO = None, _: Principal = Depends(require("view_dashboard"))
):
    """預約制場地使用率（計入 confirmed／in_use／completed 的預約時數 ÷ 開放時數）；入場制場地的入場人次與尖峰在場人數。"""
    return service.utilization(request.app.state.engine, request.app.state.clock, date_from, date_to)


@router.get("/fill-rate", response_model=FillRateOut, responses=_STAT_ERRORS)
def dashboard_fill_rate(
    request: Request, date_from: _FROM = None, date_to: _TO = None, _: Principal = Depends(require("view_dashboard"))
):
    """課程滿班率（enrolled／attended／absent 人數 ÷ 未停課場次名額合計）。"""
    return service.fill_rate(request.app.state.engine, request.app.state.clock, date_from, date_to)


@router.get("/revenue", response_model=RevenueOut, responses=_STAT_ERRORS)
def dashboard_revenue(
    request: Request, date_from: _FROM = None, date_to: _TO = None, _: Principal = Depends(require("view_dashboard"))
):
    """營收＝付款 − 退款，依場地預約、會員票券、課程報名分列並給總額。"""
    return service.revenue(request.app.state.engine, request.app.state.clock, date_from, date_to)
