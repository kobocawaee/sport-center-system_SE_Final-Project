"""R 錯誤格式（AD-12）：所有錯誤同一格式、狀態碼正確、不洩漏內容。"""
import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.main import create_app
from app.platform.errors import DomainError, ErrorSpec, register_errors
from app.platform.settings import Settings

pytestmark = pytest.mark.integration

register_errors({"RESERVATION_OVERLAP": ErrorSpec(409, "該時段已被預約")})


class Body(BaseModel):
    name: str
    count: int


@pytest.fixture
def client():
    app = create_app(Settings(app_env="test", database_url=Settings().test_database_url))
    r = APIRouter(prefix="/api/v1/_test")

    @r.get("/overlap")
    def overlap():
        raise DomainError("RESERVATION_OVERLAP", {"venue_id": 3})

    @r.get("/unauth")
    def unauth():
        raise DomainError("UNAUTHENTICATED")

    @r.get("/forbidden")
    def forbidden():
        raise DomainError("FORBIDDEN")

    @r.get("/notfound")
    def notfound():
        raise DomainError("NOT_FOUND")

    @r.get("/unregistered")
    def unregistered():
        raise DomainError("NOT_REGISTERED")

    @r.get("/boom")
    def boom():
        raise RuntimeError("secret")

    @r.post("/body")
    def body(b: Body):
        return {"ok": True}

    app.include_router(r)
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def assert_error(resp, status, code):
    assert resp.status_code == status
    data = resp.json()
    assert set(data) == {"error"}
    err = data["error"]
    assert set(err) == {"code", "message", "details"}
    assert err["code"] == code
    assert isinstance(err["details"], dict)
    assert any("\u4e00" <= ch <= "\u9fff" for ch in err["message"])  # 繁中訊息
    return err


def test_domain_error_409_with_details(client):
    err = assert_error(client.get("/api/v1/_test/overlap"), 409, "RESERVATION_OVERLAP")
    assert err["details"] == {"venue_id": 3}


def test_validation_error_400_lists_fields(client):
    r = client.post("/api/v1/_test/body", json={"name": "x"})
    err = assert_error(r, 400, "VALIDATION_ERROR")
    assert [f["field"] for f in err["details"]["fields"]] == ["count"]


def test_validation_error_does_not_echo_input(client):
    r = client.post("/api/v1/_test/body", json={"name": "hunter2-secret", "count": "abc"})
    assert r.status_code == 400
    assert "hunter2-secret" not in r.text and "abc" not in r.text.replace("count", "")


@pytest.mark.parametrize(
    "path,status,code",
    [("unauth", 401, "UNAUTHENTICATED"), ("forbidden", 403, "FORBIDDEN"), ("notfound", 404, "NOT_FOUND")],
)
def test_401_403_404_have_empty_details(client, path, status, code):
    err = assert_error(client.get(f"/api/v1/_test/{path}"), status, code)
    assert err["details"] == {}


def test_unregistered_code_becomes_500(client):
    r = client.get("/api/v1/_test/unregistered")
    err = assert_error(r, 500, "INTERNAL_ERROR")
    assert "NOT_REGISTERED" not in r.text and err["details"] == {}


def test_unknown_route_404_same_format(client):
    assert_error(client.get("/api/v1/nope"), 404, "NOT_FOUND")


def test_wrong_method_405_same_format(client):
    assert_error(client.post("/api/v1/health"), 405, "METHOD_NOT_ALLOWED")


def test_unhandled_exception_500_without_leak(client):
    r = client.get("/api/v1/_test/boom")
    assert_error(r, 500, "INTERNAL_ERROR")
    assert "secret" not in r.text


def test_register_conflict_rejected():
    with pytest.raises(ValueError):
        register_errors({"RESERVATION_OVERLAP": ErrorSpec(422, "不同")})


def test_openapi_documents_error_response_not_422(client):
    schema = client.get("/openapi.json").json()
    assert "ErrorResponse" in schema["components"]["schemas"]
    assert "ErrorBody" in schema["components"]["schemas"]
    assert "HTTPValidationError" not in schema["components"]["schemas"]
    post = schema["paths"]["/api/v1/_test/body"]["post"]["responses"]
    assert "422" not in post and "400" in post
