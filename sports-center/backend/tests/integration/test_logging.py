import io
import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.platform.logging import JsonFormatter

pytestmark = pytest.mark.integration


def test_request_logs_are_json_with_request_id_and_now(app):
    # 請求進行中即時格式化（request_id 來自 contextvar），故掛一個寫入 StringIO 的 handler
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    handler.setFormatter(JsonFormatter())
    app_logger = logging.getLogger("app")
    app_logger.addHandler(handler)
    try:
        with TestClient(app) as client:
            r = client.get("/api/v1/health", headers={"X-Request-ID": "rid-123"})
    finally:
        app_logger.removeHandler(handler)
    assert r.headers["X-Request-ID"] == "rid-123"
    lines = [json.loads(line) for line in buf.getvalue().splitlines() if line]
    entries = [e for e in lines if e["logger"] == "app.access"]
    assert entries, "應有存取日誌"
    entry = entries[-1]
    assert entry["request_id"] == "rid-123"
    assert entry["now"].endswith("+08:00")
    assert "principal" in entry
    assert entry["status"] == 200


def test_unhandled_exception_still_writes_500_access_log(app):
    def boom():
        raise RuntimeError("boom")

    app.add_api_route("/boom", boom)
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    handler.setFormatter(JsonFormatter())
    app_logger = logging.getLogger("app")
    app_logger.addHandler(handler)
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            r = client.get("/boom", headers={"X-Request-ID": "rid-500"})
    finally:
        app_logger.removeHandler(handler)
    assert r.status_code == 500
    lines = [json.loads(line) for line in buf.getvalue().splitlines() if line]
    entries = [e for e in lines if e["logger"] == "app.access"]
    assert entries, "未處理例外也應有存取日誌"
    assert entries[-1]["status"] == 500
    assert entries[-1]["request_id"] == "rid-500"


def test_response_has_generated_request_id(app):
    with TestClient(app) as client:
        r = client.get("/api/v1/health")
    assert r.headers["X-Request-ID"]
