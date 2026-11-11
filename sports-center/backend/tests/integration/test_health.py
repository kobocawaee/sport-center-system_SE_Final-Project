import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.platform.settings import Settings

pytestmark = pytest.mark.integration


def test_health_ok(app):
    with TestClient(app) as client:
        r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "ok"}


def test_health_db_down_returns_503_without_leaking_url():
    bad = Settings(
        app_env="test",
        database_url="postgresql+psycopg://x:secretpw@127.0.0.1:1/none?connect_timeout=1",
    )
    with TestClient(create_app(bad)) as client:
        r = client.get("/api/v1/health")
    assert r.status_code == 503
    assert r.json() == {"status": "error", "db": "unavailable"}
    assert "secretpw" not in r.text
