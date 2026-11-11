from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from app.platform.clock import TAIPEI, FixedClock
from app.platform.errors import DomainError
from app.platform.notify import NoopNotifier, register_notifier, reset_notifier
from app.platform.uow import open_uow

pytestmark = pytest.mark.integration

CLOCK = FixedClock(datetime(2026, 11, 11, 9, 0, tzinfo=TAIPEI))
INSERT = (
    "INSERT INTO rule_parameter (param_key, param_value, value_type, description) "
    "VALUES ('x_uow_probe', '1', 'int', 't')"
)
COUNT = "SELECT count(*) FROM rule_parameter WHERE param_key='x_uow_probe'"


def _cleanup(engine):
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM rule_parameter WHERE param_key='x_uow_probe'"))


def test_例外時回滾並原樣重拋(migrated_engine):
    _cleanup(migrated_engine)
    try:
        with pytest.raises(DomainError):
            with open_uow(migrated_engine, CLOCK) as uow:
                uow.session.execute(text(INSERT))
                raise DomainError("X_ERR")
        with migrated_engine.connect() as conn:
            assert conn.execute(text(COUNT)).scalar() == 0
    finally:
        _cleanup(migrated_engine)


def test_正常離開時提交(migrated_engine):
    _cleanup(migrated_engine)
    try:
        with open_uow(migrated_engine, CLOCK) as uow:
            uow.session.execute(text(INSERT))
        with migrated_engine.connect() as conn:
            assert conn.execute(text(COUNT)).scalar() == 1
    finally:
        _cleanup(migrated_engine)


def test_now_取自_clock且暴露_rules(migrated_engine):
    with open_uow(migrated_engine, CLOCK) as uow:
        assert uow.now == CLOCK.now()
        assert uow.rules.get("reservation_daily_cap_hours") == 2
        assert isinstance(uow.notifier, NoopNotifier)


def test_非_domain_例外也回滾並原樣重拋(migrated_engine):
    _cleanup(migrated_engine)
    try:
        with pytest.raises(RuntimeError, match="boom"):
            with open_uow(migrated_engine, CLOCK) as uow:
                uow.session.execute(text(INSERT))
                raise RuntimeError("boom")
        with migrated_engine.connect() as conn:
            assert conn.execute(text(COUNT)).scalar() == 0
    finally:
        _cleanup(migrated_engine)


def test_now_開啟時只取一次(migrated_engine):
    clock = FixedClock(datetime(2026, 11, 11, 9, 0, tzinfo=TAIPEI))
    with open_uow(migrated_engine, clock) as uow:
        opened = uow.now
        clock.advance(timedelta(hours=1))
        assert uow.now == opened


def test_notifier_於存取時讀註冊點(migrated_engine):
    class Fake:
        def notify(self, uow, member_id, event_type, payload):
            pass

    fake = Fake()
    reset_notifier()
    try:
        with open_uow(migrated_engine, CLOCK) as uow:
            assert isinstance(uow.notifier, NoopNotifier)
            register_notifier(fake)  # uow 開啟之後才註冊，仍須生效
            assert uow.notifier is fake
            reset_notifier()
            assert isinstance(uow.notifier, NoopNotifier)
    finally:
        reset_notifier()
