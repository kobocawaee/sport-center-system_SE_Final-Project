"""JSON 結構化日誌：每行含 request_id、principal、now；不記錄密碼與 token。"""
import json
import logging
from contextvars import ContextVar
from datetime import datetime
from zoneinfo import ZoneInfo

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
principal_var: ContextVar[str] = ContextVar("principal", default="anonymous")

_TAIPEI = ZoneInfo("Asia/Taipei")


def _now_iso() -> str:
    # Story 1.4 起改接 Clock；此處暫以台北時區 aware 時間產生
    return datetime.now(_TAIPEI).isoformat()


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
