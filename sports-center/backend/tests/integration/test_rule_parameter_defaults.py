import psycopg.errors
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

pytestmark = pytest.mark.integration

EXPECTED = {
    "reservation_window_days": ("14", "int"),
    "reservation_daily_cap_hours": ("2", "int"),
    "payment_deadline_hours": ("24", "int"),
    "checkin_window_minutes": ("15", "int"),
    "punch_card_fee_rate": ("0.10", "decimal"),
    "suspension_threshold": ("3", "int"),
    "suspension_days": ("30", "int"),
    "reservation_cancel_refund_days_before": ("1", "int"),
    "session_cancel_refund_hours_before": ("24", "int"),
    "waitlist_cutoff_hours": ("2", "int"),
}

INSERT = (
    "INSERT INTO rule_parameter (param_key, param_value, value_type, description) "
    "VALUES (:k, '1', :t, 'x')"
)


def test_defaults_present(db_session):
    rows = db_session.execute(text("SELECT param_key, param_value, value_type FROM rule_parameter")).all()
    actual = {k: (v, t) for k, v, t in rows}
    for key, expected in EXPECTED.items():
        assert actual[key] == expected


def test_duplicate_key_rejected(db_session):
    with pytest.raises(IntegrityError) as exc:
        db_session.execute(text(INSERT), {"k": "suspension_days", "t": "int"})
    assert isinstance(exc.value.orig, psycopg.errors.UniqueViolation)


def test_invalid_value_type_rejected(db_session):
    with pytest.raises(IntegrityError) as exc:
        db_session.execute(text(INSERT), {"k": "x_probe", "t": "ratio"})
    assert isinstance(exc.value.orig, psycopg.errors.CheckViolation)


def test_updated_at_defaults_to_now(db_session):
    """省略 updated_at 時，DB 預設值必須等於交易時間 now()（不是 NULL、也不是固定值）。"""
    db_session.execute(text(INSERT), {"k": "x_probe", "t": "int"})
    ok = db_session.execute(
        text("SELECT updated_at = now() FROM rule_parameter WHERE param_key = 'x_probe'")
    ).scalar_one()
    assert ok is True
