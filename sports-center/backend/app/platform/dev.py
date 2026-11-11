"""開發用路由（AD-4）：只在 Settings.dev_tools_enabled 為真時才由 main.py 註冊。"""
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.platform.clock import OffsetClock
from app.platform.errors import DomainError
from app.platform.schemas import TaipeiDatetime

dev_router = APIRouter(prefix="/api/dev", tags=["dev"])


class ClockRequest(BaseModel):
    action: Literal["set", "advance", "reset"]
    at: TaipeiDatetime | None = None
    minutes: int | None = None


class ClockResponse(BaseModel):
    now: TaipeiDatetime


def _offset_clock(request: Request) -> OffsetClock:
    clock = request.app.state.clock
    if not isinstance(clock, OffsetClock):
        raise DomainError("NOT_FOUND")
    return clock


@dev_router.get("/clock", response_model=ClockResponse)
def get_clock_now(request: Request):
    return {"now": request.app.state.clock.now()}


@dev_router.post("/clock", response_model=ClockResponse)
def control_clock(body: ClockRequest, request: Request):
    clock = _offset_clock(request)
    if body.action == "set":
        if body.at is None:
            raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "at", "reason": "set 需要 at"}]})
        clock.set(body.at)
    elif body.action == "advance":
        if body.minutes is None:
            raise DomainError(
                "VALIDATION_ERROR", {"fields": [{"field": "minutes", "reason": "advance 需要 minutes"}]}
            )
        clock.advance(timedelta(minutes=body.minutes))
    else:
        clock.reset()
    return {"now": clock.now()}
