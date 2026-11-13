from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.platform import login_throttle
from app.platform.clock import FixedClock
from app.platform.errors import DomainError
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.concurrency


def test_parallel_attempts_only_first_five_may_verify_password(migrated_engine):
    """同時 N 個錯誤請求：只有前 5 個預占到名額（會去驗密碼），其餘一律 429、不驗密碼。"""
    truncate_business_tables(migrated_engine)
    clock = FixedClock(datetime(2026, 11, 12, 10, 0, tzinfo=ZoneInfo("Asia/Taipei")))

    def attempt(_):
        try:
            login_throttle.begin_attempt(migrated_engine, clock, "member", "a@x.com")
            return "verify"  # 取得名額，接著才會驗密碼
        except DomainError as exc:
            assert exc.code == "TOO_MANY_ATTEMPTS"
            return "blocked"

    try:
        with ThreadPoolExecutor(16) as pool:
            results = list(pool.map(attempt, range(16)))
        assert results.count("verify") == login_throttle.MAX_FAILURES
        assert results.count("blocked") == 16 - login_throttle.MAX_FAILURES
        with migrated_engine.connect() as c:
            row = c.execute(text("SELECT failures, locked_until FROM login_throttle")).one()
        assert row.failures == login_throttle.MAX_FAILURES and row.locked_until is not None  # 被擋的不累計
    finally:
        truncate_business_tables(migrated_engine)
