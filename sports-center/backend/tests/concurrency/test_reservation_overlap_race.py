"""Story 4.5：兩位會員同時預約同一場地同一時段，EXCLUDE 約束保證恰一筆成功、另一筆 409。"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import hash_password
from app.platform.clock import FixedClock
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.concurrency
PW = "Abc12345"
ROUNDS = 8  # 每輪用不同使用日（11/06 起），窗口內 14 天
TZ = ZoneInfo("Asia/Taipei")


@pytest.mark.rule("R1")
def test_並行預約同一時段恰一筆成功(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    try:
        app = create_app(Settings(app_env="test", database_url=test_database_url))
        app.state.clock = FixedClock(datetime(2026, 11, 5, 10, 0, tzinfo=TZ))
        h = hash_password(PW)
        with migrated_engine.begin() as c:
            for name, phone, email in [("甲", "0911111111", "a@x.com"), ("乙", "0922222222", "b@x.com")]:
                c.execute(
                    text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02',:p,:e,:h)"),
                    {"n": name, "p": phone, "e": email, "h": h},
                )
            c.execute(text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                           "VALUES ('羽球場A','羽球場','reservation',4,'08:00','22:00','open',now())"))
            for tt, price in (("weekday", 200), ("holiday", 400)):
                c.execute(text("INSERT INTO price_rule(venue_id,time_type,price,effective_date,created_at) "
                               "SELECT id,:tt,:p,'2026-01-01',now() FROM venue"), {"tt": tt, "p": price})
            venue_id = c.execute(text("SELECT id FROM venue")).scalar_one()
        clients = []
        for email in ("a@x.com", "b@x.com"):
            client = TestClient(app)
            assert client.post("/api/v1/auth/member/login", json={"email": email, "password": PW}).status_code == 200
            clients.append(client)
        # 重複多輪：拿掉場地列鎖時死結（500）約三分之一機率出現，單輪不足以穩定偵測
        for rnd in range(ROUNDS):
            barrier = Barrier(2)
            body = {"venue_id": venue_id, "start_at": f"2026-11-{6 + rnd:02d}T10:00:00+08:00", "hours": 1}

            def post(client: TestClient) -> int:
                barrier.wait()
                return client.post("/api/v1/reservations", json=body).status_code

            with ThreadPoolExecutor(2) as pool:
                codes = sorted(pool.map(post, clients))
            assert codes == [201, 409], (rnd, codes)
        with migrated_engine.connect() as c:
            assert c.execute(text("SELECT count(*) FROM reservation")).scalar() == ROUNDS
    finally:
        truncate_business_tables(migrated_engine)


@pytest.mark.rule("R10")
def test_R10_同會員並行預約不同場地_合計不超過上限(migrated_engine, test_database_url):
    """Story 4.6：同一會員同時預約兩個不同羽球場各 2 小時、同使用日，鎖定 member 列後統計，恰一筆成功。"""
    truncate_business_tables(migrated_engine)
    try:
        app = create_app(Settings(app_env="test", database_url=test_database_url))
        app.state.clock = FixedClock(datetime(2026, 11, 5, 10, 0, tzinfo=TZ))
        with migrated_engine.begin() as c:
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('甲','2000-01-02','0911111111','a@x.com',:h)"),
                {"h": hash_password(PW)},
            )
            for name in ("羽球場A", "羽球場B"):
                c.execute(text("INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
                               "VALUES (:n,'羽球場','reservation',4,'08:00','22:00','open',now())"), {"n": name})
            for tt, price in (("weekday", 200), ("holiday", 400)):
                c.execute(text("INSERT INTO price_rule(venue_id,time_type,price,effective_date,created_at) "
                               "SELECT id,:tt,:p,'2026-01-01',now() FROM venue"), {"tt": tt, "p": price})
            venue_ids = [r[0] for r in c.execute(text("SELECT id FROM venue ORDER BY name"))]
        clients = []
        for _ in range(2):  # 同一會員兩個 session
            client = TestClient(app)
            assert client.post("/api/v1/auth/member/login", json={"email": "a@x.com", "password": PW}).status_code == 200
            clients.append(client)
        for rnd in range(ROUNDS):
            barrier = Barrier(2)
            day = f"2026-11-{6 + rnd:02d}"

            def post(args) -> tuple[int, str | None]:
                client, vid = args
                barrier.wait()
                res = client.post("/api/v1/reservations", json={"venue_id": vid, "start_at": f"{day}T10:00:00+08:00", "hours": 2})
                return res.status_code, (res.json().get("error", {}).get("code") if res.status_code != 201 else None)

            with ThreadPoolExecutor(2) as pool:
                results = sorted(pool.map(post, zip(clients, venue_ids)), key=lambda r: r[0])
            assert results == [(201, None), (422, "DAILY_CAP_EXCEEDED")], (rnd, results)
        with migrated_engine.connect() as c:
            # 每個使用日恰有一筆成功（2 小時）：逐日檢查，不只看最大值
            per_day = c.execute(text("SELECT use_date, sum(EXTRACT(EPOCH FROM end_at-start_at)/3600) FROM reservation "
                                     "GROUP BY use_date")).all()
            assert len(per_day) == ROUNDS and all(h == 2 for _, h in per_day), per_day
    finally:
        truncate_business_tables(migrated_engine)
