from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.main import create_app
from app.platform.db import make_engine
from app.platform.settings import Settings

ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"
# 清表時保留：Alembic 版本表與 migration 植入的規則參數、身分別折扣
KEEP_TABLES = {"alembic_version", "rule_parameter", "category_discount"}


def alembic_config(url: str) -> Config:
    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["url"] = url
    return cfg


@pytest.fixture
def app():
    return create_app(Settings(app_env="test", database_url=Settings().test_database_url))


def assert_safe_test_database_url(url: str) -> None:
    """防呆：資料庫名稱必須以 _test 結尾，否則中止整個 pytest session。

    測試會 downgrade／TRUNCATE，若 TEST_DATABASE_URL 誤指向 dev 或正式庫會清掉資料。
    """
    name = make_url(url).database or ""
    if not name.endswith("_test"):
        pytest.exit(
            f"拒絕執行：測試資料庫名稱 {name!r} 不是以 _test 結尾，疑似誤指向非測試庫。",
            returncode=2,
        )


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = Settings().test_database_url
    assert_safe_test_database_url(url)
    return url


@pytest.fixture(scope="session")
def migrated_engine(test_database_url):
    """測試 session 開始時把 sports_test 升級到 head（schema 只經 Alembic）。"""
    command.upgrade(alembic_config(test_database_url), "head")
    engine = make_engine(test_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(migrated_engine):
    """每個測試一個外層交易，結束時 rollback，測試之間互不可見。"""
    with migrated_engine.connect() as conn:
        outer = conn.begin()
        session = Session(bind=conn, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            outer.rollback()


def truncate_business_tables(engine) -> None:
    """清空所有業務表（保留 alembic_version 與 rule_parameter）。供會真的 commit 的並行測試使用。"""
    names = [t for t in inspect(engine).get_table_names() if t not in KEEP_TABLES]
    if not names:
        return
    quoted = ", ".join(f'"{n}"' for n in names)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {quoted} RESTART IDENTITY CASCADE"))


@pytest.fixture
def independent_connections(test_database_url, migrated_engine):
    """回傳工廠 `make(n)`：產生 n 條彼此獨立、可各自 commit 的連線，供多執行緒並行測試使用。

    注意：PostgreSQL 預設 max_connections=100；Story 4.11 的 100 執行緒情境
    （再加上其他連線）需先調高 db 的 max_connections。
    teardown 會關閉所有連線並清空業務表，因為這些連線的 commit 不會被回滾。
    """
    engines = []
    connections = []

    def make(n: int):
        engine = make_engine(test_database_url)
        engines.append(engine)
        new = [engine.connect() for _ in range(n)]
        connections.extend(new)
        return new

    yield make
    for conn in connections:
        conn.close()
    for engine in engines:
        engine.dispose()
    truncate_business_tables(migrated_engine)


@pytest.fixture(autouse=True)
def _restore_noop_notifier():
    """`create_app()` 會註冊 NotificationService（全域註冊點）；每個測試前後都還原為 NoopNotifier，避免互相影響。
    需要真實通知的測試自行 `register_notifier(NotificationService())`。"""
    from app.platform.notify import reset_notifier

    reset_notifier()
    yield
    reset_notifier()
