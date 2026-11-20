import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from app.health import router as health_router
from app.modules.access import errors as _access_errors  # noqa: F401  匯入即註冊錯誤碼
from app.modules.access.jobs import AUTO_EXIT_JOB
from app.modules.access.payable import MemberTicketSource
from app.modules.access.router import counter_router as counter_tickets_router
from app.modules.access.router import entry_router as entry_scan_router
from app.modules.access.router import counter_members_router as counter_members_tickets_router
from app.modules.access.router import member_tickets_router, my_entries_router
from app.modules.access.router import router as access_router
from app.modules.booking import errors as _booking_errors  # noqa: F401  匯入即註冊錯誤碼
from app.modules.booking.jobs import COMPLETE_JOB, EXPIRE_JOB
from app.modules.booking.no_show_job import NO_SHOW_JOB
from app.modules.booking.payable import ReservationSource
from app.modules.booking.router import counter_reservations_router
from app.modules.booking.router import router as booking_router
from app.modules.compliance import errors as _compliance_errors  # noqa: F401  匯入即註冊錯誤碼
from app.modules.compliance.router import router as compliance_router
from app.modules.courses import errors as _courses_errors  # noqa: F401  匯入即註冊錯誤碼
from app.modules.courses.jobs import EXPIRE_PENDING_JOB, PROMOTE_SWEEP_JOB, WAITLIST_CUTOFF_JOB
from app.modules.courses.payable import EnrollmentSource
from app.modules.courses.router import coach_router as course_coach_router
from app.modules.courses.router import router as courses_router
from app.modules.courses.router import enrollments_router as course_enrollments_router
from app.modules.courses.router import sessions_router as course_sessions_router
from app.modules.identity import errors as _identity_errors  # noqa: F401  匯入即註冊錯誤碼
from app.modules.identity.notification_service import NotificationService
from app.modules.identity.router import router as identity_router
from app.modules.payments import errors as _payments_errors  # noqa: F401  匯入即註冊錯誤碼
from app.modules.payments.router import router as payments_router
from app.modules.payments.source import register_source_if_absent
from app.modules.reporting.router import router as dashboard_router
from app.modules.rules import errors as _rules_errors  # noqa: F401  匯入即註冊錯誤碼
from app.modules.rules.router import router as rules_router
from app.modules.venues.router import router as venues_router
from app.platform.notify import register_notifier
from app.platform.auth import auth_router
from app.platform.clock import build_clock
from app.platform.dev import dev_router
from app.platform.db import make_engine
from app.platform.errors import install_error_handlers, unhandled_response
from app.platform.logging import clock_var, principal_var, request_id_var, setup_logging
from app.platform.scheduler import build_scheduler
from app.platform.scheduler import registry as scheduler_registry
from app.platform.settings import Settings, get_settings

access_log = logging.getLogger("app.access")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 排程器只在應用真正啟動（lifespan）時才開始計時；測試用 TestClient 不進入 with 則不會啟動
    app.state.scheduler.start()
    try:
        yield
    finally:
        app.state.scheduler.shutdown(wait=False)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging()
    app = FastAPI(title="運動中心整合管理系統", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = make_engine(settings.database_url)
    app.state.clock = build_clock(settings)
    # 自動計時不受 dev tools 開關影響（production 也要註冊）
    app.state.scheduler = build_scheduler(app)
    install_error_handlers(app)
    # 站內通知（Story 2.9）：以 identity 的實作取代預設 no-op；測試以 conftest 的 fixture 還原
    register_notifier(NotificationService())
    # 付款來源（Story 4.7）：建立 app 時若尚無註冊就掛上；測試可先放 FakeSource
    register_source_if_absent("reservation", ReservationSource())
    register_source_if_absent("member_ticket", MemberTicketSource())
    register_source_if_absent("enrollment", EnrollmentSource())
    # 排程 job（Story 4.8）：以真實實作取代空殼，重複建立 app 無副作用
    scheduler_registry.replace(EXPIRE_JOB)
    scheduler_registry.replace(COMPLETE_JOB)
    scheduler_registry.replace(AUTO_EXIT_JOB)  # 閉館自動離場（Story 5.8）
    # 未到場判定（Story 7.1）沒有空殼可取代，改為註冊；create_app 會被重複呼叫，已註冊就略過
    if all(j.name != NO_SHOW_JOB.name for j in scheduler_registry.jobs()):
        scheduler_registry.register(NO_SHOW_JOB)
    # 候補截止（Story 8.4）、待繳費逾期與遞補補掃（Story 8.6）同上：未註冊才註冊
    for _job in (WAITLIST_CUTOFF_JOB, EXPIRE_PENDING_JOB, PROMOTE_SWEEP_JOB):
        if all(j.name != _job.name for j in scheduler_registry.jobs()):
            scheduler_registry.register(_job)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = request_id_var.set(rid)
        clock_token = clock_var.set(request.app.state.clock)
        start = time.perf_counter()
        def log_access(status: int) -> None:
            principal_var.set(getattr(request.state, "principal", "anonymous"))
            access_log.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": status,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 1),
                },
            )

        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = rid
            log_access(response.status_code)
            return response
        except Exception as exc:
            # 未處理例外：在 request_id 仍有效時記錄日誌並直接回統一格式 500，
            # 讓回應帶 X-Request-ID（交給最外層 ServerErrorMiddleware 會丟失標頭與日誌的 request_id）
            log_access(500)
            response = unhandled_response(exc)
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            request_id_var.reset(token)
            clock_var.reset(clock_token)

    app.include_router(health_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(identity_router, prefix="/api/v1")
    app.include_router(payments_router, prefix="/api/v1")
    app.include_router(venues_router, prefix="/api/v1")
    app.include_router(booking_router, prefix="/api/v1")
    app.include_router(compliance_router, prefix="/api/v1")
    app.include_router(courses_router, prefix="/api/v1")
    app.include_router(course_sessions_router, prefix="/api/v1")
    app.include_router(course_enrollments_router, prefix="/api/v1")
    app.include_router(course_coach_router, prefix="/api/v1")
    app.include_router(access_router, prefix="/api/v1")
    app.include_router(counter_tickets_router, prefix="/api/v1")
    app.include_router(entry_scan_router, prefix="/api/v1")
    app.include_router(member_tickets_router, prefix="/api/v1")
    app.include_router(my_entries_router, prefix="/api/v1")
    app.include_router(counter_members_tickets_router, prefix="/api/v1")
    app.include_router(counter_reservations_router, prefix="/api/v1")
    app.include_router(dashboard_router, prefix="/api/v1")
    app.include_router(rules_router, prefix="/api/v1")
    # 三層機制之一：dev tools 未啟用時不註冊，請求得到 404
    if settings.dev_tools_enabled:
        app.include_router(dev_router)
    return app


app = create_app()
