from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.platform.auth import hash_password, issue_token, parse_token, verify_password
from app.platform.settings import Settings

pytestmark = pytest.mark.unit
NOW = datetime(2026, 11, 5, 10, 0, tzinfo=ZoneInfo("Asia/Taipei"))
S = Settings(app_env="test", secret_key="k1")


def test_password_hash_argon2():
    h = hash_password("Abc12345")
    assert h.startswith("$argon2") and h != "Abc12345"
    assert verify_password("Abc12345", h) is True
    assert verify_password("wrong", h) is False
    assert verify_password("Abc12345", "not-a-hash") is False


def test_token_roundtrip_tamper_expiry():
    t = issue_token("staff", 7, NOW, S)
    assert parse_token(t, NOW, S) == ("staff", 7)
    body, sig = t.split(".")
    assert parse_token(body + "." + "0" * len(sig), NOW, S) is None
    assert parse_token("garbage", NOW, S) is None
    assert parse_token(t, NOW, Settings(app_env="test", secret_key="k2")) is None
    assert parse_token(t, NOW + timedelta(hours=S.auth_token_hours, seconds=1), S) is None


def test_production_without_secret_cannot_issue():
    with pytest.raises(RuntimeError):
        issue_token("member", 1, NOW, Settings(app_env="production"))


def test_token_carries_issued_time_and_revocation_rule():
    from app.platform.auth import parse_token_full, to_micros, token_revoked

    t = issue_token("member", 3, NOW, S)
    assert parse_token_full(t, NOW, S) == ("member", 3, to_micros(NOW))
    assert token_revoked(to_micros(NOW), None) is False  # 從未改過密碼
    assert token_revoked(to_micros(NOW), NOW) is False  # 同一瞬間簽發（改密碼後換發的 token）
    assert token_revoked(to_micros(NOW), NOW + timedelta(microseconds=1)) is True  # 改密碼在簽發之後
    assert token_revoked(to_micros(NOW), NOW - timedelta(seconds=1)) is False
    assert token_revoked(None, NOW) is True  # 舊格式 token（無簽發時間）在改過密碼後失效
    assert token_revoked(None, None) is False
