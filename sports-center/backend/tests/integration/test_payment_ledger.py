"""Story 3.1：payment 帳本約束與 pay() 核心。"""
from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

import app.main  # noqa: F401  確保 ALREADY_PAID 已註冊
from app.modules.access.payable import MemberTicketSource
from app.modules.booking.payable import ReservationSource
from app.modules.payments.service import pay, refund

from app.modules.payments.source import Prepared, register_source, unregister_source
from app.platform.auth import Principal
from app.platform.errors import _REGISTRY as ERRORS, DomainError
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

    def lock_for_refund(self, uow, source_id):
        return self.member_id

    def apply_refunded(self, uow, source_id, amount):
        pass

    def refund_preview(self, uow, payer, source_id):
        raise NotImplementedError("測試用來源不試算退款")

    def request_refund(self, uow, payer, source_id):
        raise NotImplementedError("測試用來源不申請退費")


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
    unregister_source("enrollment")  # Story 8.3 起 create_app 會註冊真實來源，這裡要的是「未註冊」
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


# ---- Story 6.1：refund ----


@pytest.fixture
def real(db_session, ids):
    """真實來源：已確認的預約（付款 500）與有效的計次票券（付款 500），皆 online_sim。"""
    s = db_session
    m1, _, _ = ids
    register_source("reservation", ReservationSource())
    register_source("member_ticket", MemberTicketSource())
    venue = s.execute(text(
        "INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) VALUES ('羽球場','羽球','reservation',4,'06:00','22:00','open',now()) RETURNING id"
    )).scalar_one()
    gym = s.execute(text(
        "INSERT INTO venue(name,venue_type,usage_mode,capacity,open_time,close_time,status,created_at) "
        "VALUES ('健身房','健身','entry',60,'06:00','22:00','open',now()) RETURNING id"
    )).scalar_one()
    rid = s.execute(text(
        "INSERT INTO reservation(member_id,venue_id,use_date,start_at,end_at,status,amount_payable,payment_deadline,created_at) "
        "VALUES (:m,:v,'2026-11-20','2026-11-20 14:00+08','2026-11-20 15:00+08','confirmed',500,'2026-11-18 00:00+08',now()) RETURNING id"
    ), {"m": m1, "v": venue}).scalar_one()
    tt = s.execute(text(
        "INSERT INTO ticket_type(name,venue_id,kind,uses,valid_days,price,status,created_at) "
        "VALUES ('10次卡',:v,'punch_card',10,90,500,'active',now()) RETURNING id"
    ), {"v": gym}).scalar_one()
    tid = s.execute(text(
        "INSERT INTO member_ticket(member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,status,amount_payable,created_at) "
        "VALUES (:m,:t,:v,'punch_card',10,10,'2026-11-01','2026-12-31','active',500,now()) RETURNING id"
    ), {"m": m1, "t": tt, "v": gym}).scalar_one()
    _raw(s, m=m1, st="reservation", sid=rid, key="kr")
    _raw(s, m=m1, st="member_ticket", sid=tid, key="kt")
    return {"reservation": rid, "member_ticket": tid}


@pytest.fixture(autouse=True)
def _cleanup_real():
    yield
    unregister_source("member_ticket")


def _refunds(s, st, sid):
    return s.execute(
        text("SELECT * FROM payment WHERE type='refund' AND source_type=:st AND source_id=:sid ORDER BY id"),
        {"st": st, "sid": sid},
    ).mappings().all()


def _ticket_status(s, tid):
    return s.execute(text("SELECT status FROM member_ticket WHERE id=:i"), {"i": tid}).scalar_one()


def _res_status(s, rid):
    return s.execute(text("SELECT status FROM reservation WHERE id=:i"), {"i": rid}).scalar_one()


@pytest.mark.parametrize("st", ["reservation", "member_ticket"])
def test_退款200_新增refund列_沿用來源與method_原付款不變(db_session, uow, ids, real, st):
    m1, _, _ = ids
    sid = real[st]
    before = _rows(db_session)
    refund(uow, Principal("member", m1), st, sid, 200)
    (r,) = _refunds(db_session, st, sid)
    assert (r["amount"], r["method"], r["member_id"], r["source_type"], r["source_id"]) == (200, "online_sim", m1, st, sid)
    assert r["idempotency_key"] is None and r["staff_id"] is None and r["created_at"] == NOW
    originals = [x for x in _rows(db_session) if x["type"] == "payment"]
    assert originals == [x for x in before if x["type"] == "payment"]  # 原付款列不變


@pytest.mark.parametrize("st", ["reservation", "member_ticket"])
def test_退200後再退300成功_再退301被拒不新增列(db_session, uow, ids, real, st):
    m1, _, _ = ids
    sid = real[st]
    actor = Principal("member", m1)
    refund(uow, actor, st, sid, 200)
    refund(uow, actor, st, sid, 300)  # 合計 500
    assert sum(r["amount"] for r in _refunds(db_session, st, sid)) == 500
    n = len(_rows(db_session))
    with pytest.raises(DomainError) as e:
        refund(uow, actor, st, sid, 1)
    assert e.value.code == "REFUND_EXCEEDS_PAYMENT"
    assert len(_rows(db_session)) == n


def test_先退200_再退301_被拒(db_session, uow, ids, real):
    m1, _, _ = ids
    refund(uow, Principal("member", m1), "reservation", real["reservation"], 200)
    with pytest.raises(DomainError) as e:
        refund(uow, Principal("member", m1), "reservation", real["reservation"], 301)
    assert e.value.code == "REFUND_EXCEEDS_PAYMENT"
    assert len(_refunds(db_session, "reservation", real["reservation"])) == 1


def test_沒有payment列_NO_PAYMENT_TO_REFUND(db_session, uow, ids, real):
    m1, _, _ = ids
    db_session.execute(text("INSERT INTO ticket_type(name,venue_id,kind,uses,valid_days,price,status,created_at) "
                            "SELECT '另一種', venue_id, kind, uses, valid_days, price, status, now() FROM ticket_type LIMIT 1"))
    tid = db_session.execute(text(
        "INSERT INTO member_ticket(member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,status,amount_payable,created_at) "
        "SELECT member_id,ticket_type_id,venue_id,kind,total_uses,remaining_uses,start_date,end_date,status,amount_payable,now() "
        "FROM member_ticket LIMIT 1 RETURNING id"
    )).scalar_one()
    n = len(_rows(db_session))
    with pytest.raises(DomainError) as e:
        refund(uow, Principal("member", m1), "member_ticket", tid, 100)
    assert (e.value.code, len(_rows(db_session))) == ("NO_PAYMENT_TO_REFUND", n)


def test_員工代辦記staff_id_會員本人為空(db_session, uow, ids, real):
    m1, _, st = ids
    sid = real["reservation"]
    refund(uow, Principal("staff", st, "front_desk"), "reservation", sid, 100)
    refund(uow, Principal("member", m1), "reservation", sid, 100)
    assert [r["staff_id"] for r in _refunds(db_session, "reservation", sid)] == [st, None]


def test_counter付款的退款沿用counter且不要求staff_id(db_session, uow, ids):
    m1, _, st = ids
    register_source("reservation", FakeSource(m1))
    _raw(db_session, m=m1, sid=33, meth="counter", staff=st, key="kc")
    refund(uow, Principal("member", m1), "reservation", 33, 100)
    (r,) = _refunds(db_session, "reservation", 33)
    assert (r["method"], r["staff_id"]) == ("counter", None)


class FailingRefundSource(FakeSource):
    """apply_refunded 先寫 DB 再丟 DomainError。"""

    def apply_refunded(self, uow, source_id, amount):
        uow.session.execute(
            text("INSERT INTO notification (member_id, event_type, content, created_at) VALUES (:m, 'x', 'x', now())"),
            {"m": self.member_id},
        )
        raise DomainError("RESERVATION_NOT_PAYABLE")


def test_apply_refunded丟錯_整筆回滾_外層交易仍可用(db_session, uow, ids):
    m1, _, _ = ids
    _raw(db_session, m=m1, sid=9)
    register_source("reservation", FailingRefundSource(m1))
    with pytest.raises(DomainError) as e:
        refund(uow, Principal("member", m1), "reservation", 9, 100)
    assert e.value.code == "RESERVATION_NOT_PAYABLE"
    assert not _refunds(db_session, "reservation", 9)
    assert _side_rows(db_session) == 0
    assert len(_rows(db_session)) == 1


@pytest.mark.parametrize("amt", [0, -1, -500])
def test_金額0或負數_422_不新增列(db_session, uow, ids, real, amt):
    n = len(_rows(db_session))
    with pytest.raises(DomainError) as e:
        refund(uow, Principal("member", ids[0]), "reservation", real["reservation"], amt)
    assert e.value.code == "INVALID_REFUND_AMOUNT"
    assert ERRORS["INVALID_REFUND_AMOUNT"].status == 422
    assert len(_rows(db_session)) == n


@pytest.mark.parametrize("amt", [0, -1])
def test_金額無效_先於任何來源存取_不鎖(uow, ids, amt):
    """AC7：金額檢查必須在 `lock_for_refund` 之前；無效金額不得鎖定來源。"""

    class LockSpy(FakeSource):
        locked = 0

        def lock_for_refund(self, uow, source_id):
            self.locked += 1
            return super().lock_for_refund(uow, source_id)

    src = LockSpy(ids[0])
    register_source("reservation", src)
    with pytest.raises(DomainError) as e:
        refund(uow, Principal("member", ids[0]), "reservation", 1, amt)
    assert e.value.code == "INVALID_REFUND_AMOUNT"
    assert src.locked == 0


def test_新錯誤碼皆為422():
    for code in ("INVALID_REFUND_AMOUNT", "NO_PAYMENT_TO_REFUND", "REFUND_EXCEEDS_PAYMENT"):
        assert ERRORS[code].status == 422


def test_來源不存在_NOT_FOUND_不新增列(db_session, uow, ids, real):
    n = len(_rows(db_session))
    for st in ("reservation", "member_ticket"):
        with pytest.raises(DomainError) as e:
            refund(uow, Principal("member", ids[0]), st, 999999, 100)
        assert e.value.code == "NOT_FOUND"
    assert len(_rows(db_session)) == n


def test_未註冊的source_type_NOT_FOUND(uow, ids):
    with pytest.raises(DomainError) as e:
        refund(uow, Principal("member", ids[0]), "enrollment", 1, 100)
    assert e.value.code == "NOT_FOUND"


def test_票券退款後status為refunded_預約狀態不變(db_session, uow, ids, real):
    m1, _, _ = ids
    refund(uow, Principal("member", m1), "member_ticket", real["member_ticket"], 100)
    refund(uow, Principal("member", m1), "reservation", real["reservation"], 100)
    assert _ticket_status(db_session, real["member_ticket"]) == "refunded"
    assert _res_status(db_session, real["reservation"]) == "confirmed"


def test_票券已是refunded_不丟錯_維持refunded(db_session, uow, ids, real):
    m1, _, _ = ids
    tid = real["member_ticket"]
    refund(uow, Principal("member", m1), "member_ticket", tid, 200)
    assert _ticket_status(db_session, tid) == "refunded"
    refund(uow, Principal("member", m1), "member_ticket", tid, 300)  # 已 refunded 仍照常新增退款列
    assert _ticket_status(db_session, tid) == "refunded"
    assert [r["amount"] for r in _refunds(db_session, "member_ticket", tid)] == [200, 300]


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
