"""Story 3.1：payment 帳本約束與 pay() 核心。"""
from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

import app.main  # noqa: F401  確保 ALREADY_PAID 已註冊
from app.modules.payments.service import pay, refund
from app.modules.payments.source import Prepared, register_source, unregister_source
from app.platform.auth import Principal
from app.platform.errors import DomainError
from app.platform.uow import UnitOfWork

pytestmark = pytest.mark.integration
NOW = datetime(2026, 11, 14, 2, 0, tzinfo=timezone.utc)
INS = (
    "INSERT INTO payment (member_id, source_type, source_id, amount, type, method, staff_id, idempotency_key, created_at) "
    "VALUES (:m, :st, :sid, :amt, :t, :meth, :staff, :key, now())"
)


class FakeSource:
    def __init__(self, member_id, amount=500, fail=None, source_id=1):
        self.member_id, self.amount, self.fail, self.source_id = member_id, amount, fail, source_id
        self.applied = 0

    def prepare(self, uow, payer, target):
        return Prepared(self.member_id, self.amount, "測試項目")

    def apply_paid(self, uow, payer, target, method):
        if self.fail:
            raise self.fail
        self.applied += 1
        return self.source_id

    def apply_refunded(self, uow, source_id, amount):
        pass


@pytest.fixture
def ids(db_session):
    s = db_session
    m1 = s.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('甲','2000-01-02','0911111111','a@x.com','h') RETURNING id")).scalar_one()
    m2 = s.execute(text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES ('乙','2000-01-02','0911111112','b@x.com','h') RETURNING id")).scalar_one()
    st = s.execute(text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES ('s','front_desk','0','fd','h') RETURNING id")).scalar_one()
    return m1, m2, st


@pytest.fixture
def uow(db_session):
    return UnitOfWork(db_session, NOW)


@pytest.fixture(autouse=True)
def _cleanup():
    yield
    unregister_source("reservation")


def _rows(s):
    return s.execute(text("SELECT * FROM payment")).mappings().all()


def _raw(s, **kw):
    p = dict(m=None, st="reservation", sid=1, amt=500, t="payment", meth="online_sim", staff=None, key="k1")
    p.update(kw)
    s.execute(text(INS), p)


def test_線上付款成功(db_session, uow, ids):
    m1, _, _ = ids
    src = FakeSource(m1, source_id=77)
    register_source("reservation", src)
    pay(uow, Principal("member", m1), "reservation", object(), "online_sim", "k1")
    assert src.applied == 1
    (r,) = _rows(db_session)
    assert (r["type"], r["amount"], r["source_id"], r["staff_id"], r["created_at"]) == ("payment", 500, 77, None, NOW)


def test_他人付款_404且不寫入(db_session, uow, ids):
    m1, m2, _ = ids
    src = FakeSource(m1)
    register_source("reservation", src)
    with pytest.raises(DomainError) as e:
        pay(uow, Principal("member", m2), "reservation", object(), "online_sim", "k1")
    assert e.value.code == "NOT_FOUND"
    assert src.applied == 0 and not _rows(db_session)


def test_櫃台代付_staff_id(db_session, uow, ids):
    m1, _, st = ids
    register_source("reservation", FakeSource(m1))
    pay(uow, Principal("staff", st, "front_desk"), "reservation", object(), "counter", "k1")
    assert _rows(db_session)[0]["staff_id"] == st


def test_櫃台缺_staff_id_被_check拒絕(db_session, ids):
    m1, _, _ = ids
    with pytest.raises(IntegrityError):
        _raw(db_session, m=m1, meth="counter", staff=None)


def test_未註冊_source_type_404(uow, ids):
    with pytest.raises(DomainError) as e:
        pay(uow, Principal("member", ids[0]), "enrollment", object(), "online_sim", "k")
    assert e.value.code == "NOT_FOUND"


def test_來源拒絕_例外原樣拋出_無新增(db_session, uow, ids):
    m1, _, _ = ids
    register_source("reservation", FakeSource(m1, fail=DomainError("NOT_FOUND")))
    with pytest.raises(DomainError) as e:
        pay(uow, Principal("member", m1), "reservation", object(), "online_sim", "k1")
    assert e.value.code == "NOT_FOUND"
    assert not _rows(db_session)


def test_重複付款_ALREADY_PAID_且外層交易仍可用(db_session, uow, ids):
    m1, _, _ = ids
    register_source("reservation", FakeSource(m1, source_id=5))
    pay(uow, Principal("member", m1), "reservation", object(), "online_sim", "k1")
    with pytest.raises(DomainError) as e:
        pay(uow, Principal("member", m1), "reservation", object(), "online_sim", "k2")
    assert e.value.code == "ALREADY_PAID"
    assert len(_rows(db_session)) == 1  # 外層交易未被污染


def test_update_delete_被_trigger_拒絕(db_session, ids):
    m1, _, _ = ids
    _raw(db_session, m=m1)
    for sql in ("UPDATE payment SET amount = 1", "DELETE FROM payment"):
        with pytest.raises(DBAPIError):
            with db_session.begin_nested():
                db_session.execute(text(sql))
    assert _rows(db_session)[0]["amount"] == 500


@pytest.mark.parametrize(
    "kw",
    [
        dict(amt=0),
        dict(amt=-5),
        dict(key=None),  # payment 無 key
        dict(t="refund", key="k"),  # refund 有 key
        dict(st="bogus"),
        dict(meth="cash"),
    ],
)
def test_非法資料被_check拒絕(db_session, ids, kw):
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _raw(db_session, m=ids[0], **kw)


def test_同來源第二筆_payment被拒_refund不被擋(db_session, ids):
    m1, _, _ = ids
    _raw(db_session, m=m1)
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _raw(db_session, m=m1, key="k2")
    _raw(db_session, m=m1, t="refund", key=None)
    assert len(_rows(db_session)) == 2


def test_同會員同_key_被拒(db_session, ids):
    m1, _, _ = ids
    _raw(db_session, m=m1)
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _raw(db_session, m=m1, sid=2)


def test_refund_未實作(uow):
    with pytest.raises(NotImplementedError):
        refund(uow, Principal("staff", 1, "front_desk"), "reservation", 1, 100)


class WritingSource(FakeSource):
    """apply_paid 會真的寫 DB（用 notification 當替身列）。"""

    def apply_paid(self, uow, payer, target, method):
        uow.session.execute(
            text("INSERT INTO notification (member_id, event_type, content, created_at) VALUES (:m, 'x', 'x', now())"),
            {"m": self.member_id},
        )
        return super().apply_paid(uow, payer, target, method)


def _side_rows(s):
    return s.execute(text("SELECT count(*) FROM notification")).scalar_one()


def test_重複付款_來源副作用一併回滾(db_session, uow, ids):
    m1, _, _ = ids
    register_source("reservation", WritingSource(m1, source_id=5))
    pay(uow, Principal("member", m1), "reservation", object(), "online_sim", "k1")
    assert _side_rows(db_session) == 1
    with pytest.raises(DomainError) as e:
        pay(uow, Principal("member", m1), "reservation", object(), "online_sim", "k2")
    assert e.value.code == "ALREADY_PAID"
    assert _side_rows(db_session) == 1  # 第二次的來源寫入已回滾


def test_會員不可用_counter_方式(db_session, uow, ids):
    m1, _, _ = ids
    src = FakeSource(m1)
    register_source("reservation", src)
    with pytest.raises(DomainError) as e:
        pay(uow, Principal("member", m1), "reservation", object(), "counter", "k1")
    assert e.value.code == "FORBIDDEN"
    assert src.applied == 0 and not _rows(db_session)


def test_未知_method_400(uow, ids):
    register_source("reservation", FakeSource(ids[0]))
    with pytest.raises(DomainError) as e:
        pay(uow, Principal("member", ids[0]), "reservation", object(), "cash", "k1")
    assert e.value.code == "VALIDATION_ERROR"
