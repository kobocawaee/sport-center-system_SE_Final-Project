"""開發用路由（AD-4）：只在 Settings.dev_tools_enabled 為真時才由 main.py 註冊。"""
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.platform.clock import OffsetClock
from app.platform.errors import DomainError
from app.platform.scheduler import run_due_jobs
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


class JobResultOut(BaseModel):
    name: str
    processed: int
    failed: int


class TickResponse(BaseModel):
    now: TaipeiDatetime
    skipped: bool
    jobs: list[JobResultOut]


@dev_router.post("/scheduler/tick", response_model=TickResponse)
def scheduler_tick(request: Request):
    """手動觸發一次 tick，等同排程器的一次自動執行（以目前 Clock 為 now）。"""
    clock = request.app.state.clock
    result = run_due_jobs(clock.now(), request.app.state.engine)
    return {
        "now": result.now,
        "skipped": result.skipped,
        "jobs": [{"name": j.name, "processed": j.processed, "failed": j.failed} for j in result.jobs],
    }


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
