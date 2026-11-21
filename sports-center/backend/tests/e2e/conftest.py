"""e2e 共用 fixture：真的 commit 的整合環境（前後清表），固定 dev 時鐘，只經 HTTP 操作。

前置準備可執行 `create-admin` 與 `seed-demo`；測試步驟本身不寫 SQL（由 test_e2e_no_direct_sql 守門）。
"""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.cli.main import main as cli_main
from app.main import create_app
from app.platform.clock import FixedClock, OffsetClock
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

TAIPEI = ZoneInfo("Asia/Taipei")
NOW = "2026-11-05T10:00:00+08:00"
DEMO_PASSWORD = "Demo1234"


class E2E:
    """包住 app 與 dev 時鐘操作；每個身分各用一個 TestClient（各自的 cookie）。"""

    def __init__(self, app, settings):
        self.app = app
        self.settings = settings

    def client(self) -> TestClient:
        return TestClient(self.app)

    def set_clock(self, at: str) -> None:
        res = self.client().post("/api/dev/clock", json={"action": "set", "at": at})
        assert res.status_code == 200, res.text
        assert res.json()["now"] == at

    def reset_clock(self) -> None:
        assert self.client().post("/api/dev/clock", json={"action": "reset"}).status_code == 200

    def seed_full_gym(self) -> None:
        """前置：以目前 dev 時鐘把健身房補到 59 人在場（等同 `seed-full-gym`；時鐘直接取 app 的 dev 時鐘）。"""
        assert cli_main(["seed-full-gym"], self.settings, self.app.state.clock) == 0

    def seed_flow_c(self) -> None:
        """前置：以目前 dev 時鐘（須為 2026-11-05）建立流程 C 的展示資料（等同 `seed-flow-c`）。"""
        assert cli_main(["seed-flow-c"], self.settings, self.app.state.clock) == 0

    def tick(self) -> dict:
        res = self.client().post("/api/dev/scheduler/tick")
        assert res.status_code == 200, res.text
        return res.json()

    def member(self, email: str, password: str) -> TestClient:
        c = self.client()
        res = c.post("/api/v1/auth/member/login", json={"email": email, "password": password})
        assert res.status_code == 200, res.text
        return c

    def staff(self, username: str, password: str = DEMO_PASSWORD) -> TestClient:
        c = self.client()
        res = c.post("/api/v1/auth/staff/login", json={"username": username, "password": password})
        assert res.status_code == 200, res.text
        return c


@pytest.fixture
def e2e(migrated_engine, test_database_url, tmp_path):
    truncate_business_tables(migrated_engine)
    env = None
    try:
        # 前置（create-admin、seed-demo 會真的 commit）也要在 try 內：中途失敗時 teardown 才會清表
        settings = Settings(app_env="test", database_url=test_database_url, storage_root=tmp_path)
        for argv in (
            ["create-admin", "--username", "e2e_admin", "--name", "e2e 管理員", "--password", "Admin1234"],
            ["seed-demo"],
        ):
            assert cli_main(argv, settings) == 0
        app = create_app(settings)
        app.state.clock = OffsetClock(FixedClock(datetime(2026, 11, 5, 10, 0, tzinfo=TAIPEI)))  # 基準固定，不隨真實時間流動
        env = E2E(app, settings)
        env.set_clock(NOW)
        yield env
    finally:
        try:
            if env is not None:
                env.reset_clock()  # 測試結束重設時鐘
        finally:
            truncate_business_tables(migrated_engine)  # 重設失敗也要清表
