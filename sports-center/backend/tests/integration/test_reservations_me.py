"""Story 4.10：GET /reservations/me（本人預約紀錄）。"""
import pytest

from tests.integration.test_reservations import (  # noqa: F401  env 為 fixture
    at, client, code, env, seed_reservation,
)

pytestmark = pytest.mark.integration
URL = "/api/v1/reservations/me"
DAY = "2026-11-06"


def _seed_five(engine):
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 9, status="pending_payment", deadline=at("2026-11-05", 20))
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 10, status="confirmed")
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 11, status="in_use")
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 12, status="completed")
    seed_reservation(engine, "m@x.com", "羽球場A", DAY, 13, status="cancelled", reason="payment_timeout")
    seed_reservation(engine, "o@x.com", "羽球場A", DAY, 14)


def test_只回本人五筆_欄位與排序(env):
    app, engine = env
    _seed_five(engine)
    res = client(app, "m@x.com").get(URL)
    assert res.status_code == 200
    body = res.json()
    assert [r["status"] for r in body] == ["cancelled", "completed", "in_use", "confirmed", "pending_payment"]  # 由新到舊
    r = body[0]
    assert r["venue"]["name"] == "羽球場A" and r["use_date"] == DAY and r["amount_payable"] == 200
    assert r["start_at"].startswith("2026-11-06T13:00") and r["end_at"].startswith("2026-11-06T14:00")
    assert r["cancel_reason"] == "payment_timeout"


def test_期限與時間窗欄位只給對應狀態(env):
    app, engine = env
    _seed_five(engine)
    by = {r["status"]: r for r in client(app, "m@x.com").get(URL).json()}
    p = by["pending_payment"]
    assert p["payment_deadline"].startswith("2026-11-05T20:00") and p["server_now"].startswith("2026-11-05T10:00")
    assert by["confirmed"]["checkin_window_minutes"] == 15
    for s, r in by.items():
        if s != "pending_payment":
            assert r["payment_deadline"] is None and r["server_now"] is None
        if s != "confirmed":
            assert r["checkin_window_minutes"] is None


def test_status篩選與非法值(env):
    app, engine = env
    _seed_five(engine)
    c = client(app, "m@x.com")
    assert [r["status"] for r in c.get(URL, params={"status": "confirmed"}).json()] == ["confirmed"]
    bad = c.get(URL, params={"status": "foo"})
    assert bad.status_code == 400 and code(bad) == "VALIDATION_ERROR"


def test_無預約回空陣列(env):
    app, _ = env
    res = client(app, "s@x.com").get(URL)
    assert res.status_code == 200 and res.json() == []


def test_訪客401_員工403(env):
    app, _ = env
    g = client(app, "guest").get(URL)
    assert g.status_code == 401 and code(g) == "UNAUTHENTICATED"
    for who in ("front_desk", "sys_admin"):
        r = client(app, who).get(URL)
        assert r.status_code == 403 and code(r) == "FORBIDDEN"
