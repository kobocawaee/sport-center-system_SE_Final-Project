"""日期時間輸出：aware datetime 轉台北時區（+08:00），純日期 YYYY-MM-DD。"""
from datetime import date, datetime, timezone

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from app.main import create_app
from app.platform.schemas import TaipeiDatetime
from app.platform.settings import Settings

pytestmark = pytest.mark.integration


class Out(BaseModel):
    at: TaipeiDatetime
    day: date


def test_datetime_and_date_serialization():
    app = create_app(Settings(app_env="test", database_url=Settings().test_database_url))
    r = APIRouter()

    @r.get("/t", response_model=Out)
    def t():
        return Out(at=datetime(2026, 11, 11, 16, 0, tzinfo=timezone.utc), day=date(2026, 11, 12))

    app.include_router(r)
    with TestClient(app) as c:
        data = c.get("/t").json()
    assert data == {"at": "2026-11-12T00:00:00+08:00", "day": "2026-11-12"}


def test_naive_datetime_rejected():
    with pytest.raises(ValidationError):
        Out(at=datetime(2026, 11, 11, 16, 0), day=date(2026, 11, 12))
