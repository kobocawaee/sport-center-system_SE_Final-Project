import logging
import time
import uuid

from fastapi import FastAPI, Request

from app.health import router as health_router
from app.platform.db import make_engine
from app.platform.errors import install_error_handlers
from app.platform.logging import request_id_var, setup_logging
from app.platform.settings import Settings, get_settings

access_log = logging.getLogger("app.access")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging()
    app = FastAPI(title="運動中心整合管理系統")
    app.state.settings = settings
    app.state.engine = make_engine(settings.database_url)
    install_error_handlers(app)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = request_id_var.set(rid)
        start = time.perf_counter()
        def log_access(status: int) -> None:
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
        except Exception:
            # 未處理例外：記錄 500 存取日誌（帶 request_id）再往外拋，
            # 由全域 Exception handler（ServerErrorMiddleware）轉成統一的 500 回應
            log_access(500)
            raise
        finally:
            request_id_var.reset(token)

    app.include_router(health_router, prefix="/api/v1")
    return app


app = create_app()
