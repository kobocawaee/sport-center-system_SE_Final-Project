import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import verify_password
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration
URL = "/api/v1/members"


def body(**over):
    data = {"name": "王小明", "birth_date": "1990-05-01", "phone": "0912345678", "email": "a@x.com", "password": "Abc12345"}
    data.update(over)
    return data


@pytest.fixture
def client(migrated_engine, test_database_url):
    truncate_business_tables(migrated_engine)
    yield TestClient(create_app(Settings(app_env="test", database_url=test_database_url)))
    truncate_business_tables(migrated_engine)


def _row(engine, email):
    with engine.connect() as c:
        return c.execute(text("SELECT * FROM member WHERE email = :e"), {"e": email}).mappings().first()


def test_註冊成功(client, migrated_engine):
    res = client.post(URL, json=body())
    assert res.status_code == 201
    out = res.json()
    assert re.fullmatch(r"M\d{6}", out["member_no"])
    assert out["category"] == "general"
    assert "password" not in out and "password_hash" not in out
    row = _row(migrated_engine, "a@x.com")
    assert row["password_hash"].startswith("$argon2")
    assert verify_password("Abc12345", row["password_hash"])


def test_Email_前後空白與大小寫正規化(client, migrated_engine):
    res = client.post(URL, json=body(email="  A@X.com "))
    assert res.status_code == 201
    assert res.json()["email"] == "a@x.com"
    assert _row(migrated_engine, "a@x.com") is not None


def test_大小寫不同的重複_Email_回_409(client, migrated_engine):
    assert client.post(URL, json=body()).status_code == 201
    res = client.post(URL, json=body(email="A@X.com", name="另一人"))
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "EMAIL_TAKEN"
    with migrated_engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM member")).scalar() == 1


@pytest.mark.parametrize("pw", ["Ab12345", "12345678", "abcdefgh", "Ab1" + "x" * 126])
def test_弱密碼回_422(client, pw):
    res = client.post(URL, json=body(password=pw))
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "WEAK_PASSWORD"
    assert pw not in res.text


def test_128_碼密碼可註冊(client):
    assert client.post(URL, json=body(password="Ab1" + "x" * 125)).status_code == 201


def test_缺密碼回_401(client):
    # Story 2.5：沒送密碼只可能是登入過期的工作人員（註冊頁一定會送密碼），回 UNAUTHENTICATED
    data = body()
    del data["password"]
    res = client.post(URL, json=data)
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize("missing", ["name", "birth_date", "phone", "email"])
def test_缺欄位回_400(client, missing):
    data = body()
    del data[missing]
    res = client.post(URL, json=data)
    assert res.status_code == 400
    err = res.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert [f["field"] for f in err["details"]["fields"]] == [missing]


def test_格式錯誤的欄位不洩漏輸入值(client):
    res = client.post(URL, json=body(email="not-an-email"))
    assert res.status_code == 400
    assert "not-an-email" not in res.text


def test_連續註冊三位_member_no_互異(client):
    nos = {client.post(URL, json=body(email=f"u{i}@x.com")).json()["member_no"] for i in range(3)}
    assert len(nos) == 3


@pytest.mark.parametrize(
    "field,value",
    [
        ("phone", "abc12345"),
        ("phone", "1234567"),
        ("phone", "1" * 21),
        ("phone", "0912\u0000345678"),
        ("name", "   "),
        ("name", "字" * 51),
        ("name", "王\u0000明"),
        ("email", "a" * 250 + "@x.com"),
        ("email", "a\u0000b@x.com"),
        ("birth_date", "not-a-date"),
    ],
)
def test_欄位格式錯誤回_400(client, migrated_engine, field, value):
    res = client.post(URL, json=body(**{field: value}))
    assert res.status_code == 400
    err = res.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert [f["field"] for f in err["details"]["fields"]] == [field]
    with migrated_engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM member")).scalar() == 0
