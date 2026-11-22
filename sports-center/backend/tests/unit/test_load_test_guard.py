"""Story 10.4：backend/tools/load_test.py 的安全守門——絕不能對開發資料庫或非 demo 環境送請求。"""
import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

SCRIPTS = Path(__file__).resolve().parents[2] / "tools"  # backend/tools/（容器內為 /srv/backend/tools）
DEMO_URL = "postgresql+psycopg://sports:sports_dev_pw@db:5432/sports_demo"


@pytest.fixture(scope="module")
def lt():
    path = SCRIPTS / "load_test.py"
    assert path.exists(), f"找不到 {path}"
    spec = importlib.util.spec_from_file_location("load_test_under_test", path)
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SCRIPTS))
    spec.loader.exec_module(m)
    return m


@pytest.fixture(autouse=True)
def _in_container(lt, monkeypatch):
    """預設視為在 api 容器內，讓各測試只檢驗它要檢驗的那一條；不在容器的情況另有測試。"""
    monkeypatch.setattr(lt, "in_api_container", lambda: True)


def _env(monkeypatch, app_env, url):
    for k, v in (("APP_ENV", app_env), ("DATABASE_URL", url)):
        if v is None:
            monkeypatch.delenv(k, raising=False)
        else:
            monkeypatch.setenv(k, v)


def test_demo環境_sports_demo_本機_通過(lt, monkeypatch):
    _env(monkeypatch, "demo", DEMO_URL)
    assert lt.guard("http://localhost:8000") is None
    assert lt.guard("http://127.0.0.1:8000") is None


@pytest.mark.parametrize("db", ["sports_dev", "sports_test", "sports_demo2", "xsports_demo", ""])
def test_資料庫不是sports_demo_一律拒絕(lt, monkeypatch, db):
    _env(monkeypatch, "demo", f"postgresql+psycopg://sports:pw@db:5432/{db}")
    assert "sports_demo" in lt.guard("http://localhost:8000")


@pytest.mark.parametrize("app_env", ["dev", "production", "test", "", None])
def test_APP_ENV不是demo_拒絕(lt, monkeypatch, app_env):
    _env(monkeypatch, app_env, DEMO_URL)
    assert "APP_ENV" in lt.guard("http://localhost:8000")


def test_沒有DATABASE_URL_拒絕(lt, monkeypatch):
    _env(monkeypatch, "demo", None)
    assert lt.guard("http://localhost:8000")


@pytest.mark.parametrize("url", ["http://example.com", "http://10.0.0.5:8000", "https://sports.example.org"])
def test_目標不是本機_拒絕(lt, monkeypatch, url):
    _env(monkeypatch, "demo", DEMO_URL)
    assert "本機" in lt.guard(url)


def test_不在api容器內_即使環境變數全對也拒絕(lt, monkeypatch):
    """主機上殘留 demo 環境變數、api 卻連著 sports_dev 的情況：環境變數不能代表 api 連的資料庫。"""
    _env(monkeypatch, "demo", DEMO_URL)
    monkeypatch.setattr(lt, "in_api_container", lambda: False)
    why = lt.guard("http://localhost:8000")
    assert "api 容器" in why and "docker compose exec" in why


def test_容器判斷_沒有dockerenv就不算在容器內(lt, monkeypatch):
    class FakePath:
        def __init__(self, exists):
            self._exists = exists

        def exists(self):
            return self._exists

    monkeypatch.undo()  # 還原 autouse 的 in_api_container 取代
    monkeypatch.setattr(lt, "Path", lambda p: FakePath(False) if p == "/.dockerenv" else Path(p))
    assert lt.in_api_container() is False


def test_main不在容器內_結束碼2_不執行任何請求(lt, monkeypatch, capsys):
    _env(monkeypatch, "demo", DEMO_URL)
    monkeypatch.setattr(lt, "in_api_container", lambda: False)

    def boom(*a, **k):
        raise AssertionError("守門失敗時不得進入請求流程")

    monkeypatch.setattr(lt.asyncio, "run", boom)
    assert lt.main([]) == 2
    assert "docker compose exec" in capsys.readouterr().err


def test_main守門失敗_結束碼2_不執行任何請求(lt, monkeypatch, capsys):
    _env(monkeypatch, "dev", "postgresql+psycopg://sports:pw@db:5432/sports_dev")

    def boom(*a, **k):
        raise AssertionError("守門失敗時不得進入請求流程")

    monkeypatch.setattr(lt.asyncio, "run", boom)
    assert lt.main([]) == 2
    assert "拒絕執行" in capsys.readouterr().err


def test_百分位數與分類(lt):
    assert lt.pct([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.95) == 10
    assert lt.pct([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.5) == 5
    assert lt.pct([7], 0.95) == 7

    class R:
        def __init__(self, status, code=""):
            self.status_code, self._code = status, code

        def json(self):
            return {"error": {"code": self._code}}

    assert lt.classify(R(201)) == ("ok", "")
    assert lt.classify(R(422, "VENUE_FULL")) == ("rejected", "VENUE_FULL")
    assert lt.classify(R(409, "SESSION_FULL")) == ("rejected", "SESSION_FULL")
    assert lt.classify(R(500, "VENUE_FULL"))[0] == "error"  # 5xx 即使帶預期碼也算錯誤
    assert lt.classify(R(401, "UNAUTHENTICATED"))[0] == "error"
    assert lt.classify(R(422, "VALIDATION_ERROR"))[0] == "error"
