"""JSON 結構化日誌：每行含 request_id、principal、now；不記錄密碼與 token。"""
import json
import logging
from contextvars import ContextVar

from app.platform.clock import Clock, SystemClock

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
principal_var: ContextVar[str] = ContextVar("principal", default="anonymous")

# 由請求中介層設定為應用的 Clock；請求之外（啟動、測試）退回 SystemClock
clock_var: ContextVar[Clock | None] = ContextVar("clock", default=None)
_fallback_clock = SystemClock()


def _now_iso() -> str:
    return (clock_var.get() or _fallback_clock).now().isoformat()


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
            "principal": principal_var.get(),
            "now": _now_iso(),
        }
        for key in ("method", "path", "status", "duration_ms"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def setup_logging() -> None:
    """未經 uvicorn log-config 啟動（如測試、直接執行）時的備援設定。"""
    logger = logging.getLogger("app")
    if logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
