"""認證骨架（AD-10）：argon2 密碼雜湊、簽章 token（HttpOnly cookie）、每請求重查 DB 的 Principal。

- 會員與員工分表、登入端點分開；token 只放身分（kind、id）與到期時間，角色與狀態每次都從 DB 讀。
- 日誌與回應不含密碼與 token；登入失敗一律 INVALID_CREDENTIALS。
"""
import base64
import hashlib
import hmac
import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import Column, BigInteger, MetaData, String, Table, Text, select
from sqlalchemy.orm import Session

from app.platform.errors import DomainError
from app.platform.settings import Settings

COOKIE_NAME = "session"
_DEV_SECRET = "dev-only-insecure-secret"

_hasher = PasswordHasher()
# 帳號不存在時仍做一次驗證，讓回應時間不洩漏帳號是否存在
_DUMMY_HASH = _hasher.hash("dummy-password-for-timing")

_meta = MetaData()
member_t = Table(
    "member", _meta,
    Column("id", BigInteger), Column("email", String), Column("password_hash", Text),
)
staff_t = Table(
    "staff", _meta,
    Column("id", BigInteger), Column("username", String), Column("password_hash", Text),
    Column("role", String), Column("status", String),
)


def hash_password(plain: str) -> str:
    return _hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, plain)
    except (VerificationError, InvalidHashError):
        return False


@dataclass(frozen=True)
class Principal:
    kind: Literal["member", "staff"]
    id: int
    role: str | None = None  # 會員為 None；員工為 front_desk|coach|ops_manager|sys_admin


# ---- token ----

def _secret(settings: Settings) -> bytes:
    if settings.secret_key:
        return settings.secret_key.encode()
    if settings.app_env == "production":
        raise RuntimeError("production 必須設定 SECRET_KEY")
    return _DEV_SECRET.encode()


def _sign(body: str, settings: Settings) -> str:
    return hmac.new(_secret(settings), body.encode(), hashlib.sha256).hexdigest()


def issue_token(kind: str, ident: int, now, settings: Settings) -> str:
    exp = int((now + timedelta(hours=settings.auth_token_hours)).timestamp())
    body = base64.urlsafe_b64encode(json.dumps({"k": kind, "i": ident, "e": exp}).encode()).decode()
    return f"{body}.{_sign(body, settings)}"


def parse_token(token: str, now, settings: Settings) -> tuple[str, int] | None:
    """簽章正確且未過期才回 (kind, id)，否則 None。"""
    try:
        body, sig = token.split(".", 1)
        if not hmac.compare_digest(sig, _sign(body, settings)):
            return None
        data = json.loads(base64.urlsafe_b64decode(body.encode()))
        if data["k"] not in ("member", "staff") or int(data["e"]) <= now.timestamp():
            return None
        return data["k"], int(data["i"])
    except (ValueError, KeyError, TypeError, OverflowError):
        return None


def set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        COOKIE_NAME, token, max_age=settings.auth_token_hours * 3600,
        httponly=True, samesite="lax", secure=settings.app_env == "production", path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax")


# ---- 依賴 ----

def get_session(request: Request) -> Iterator[Session]:
    """唯讀用的請求 session（此骨架只查詢；寫入交易由 Story 1.7 的 uow 負責）。"""
    with Session(request.app.state.engine) as session:
        yield session


def current_principal(request: Request, session: Session = Depends(get_session)) -> Principal | None:
    """每請求重查 DB：帳號不存在，或員工 status != active，視為未登入（None）。"""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    settings: Settings = request.app.state.settings
    try:
        parsed = parse_token(token, request.app.state.clock.now(), settings)
    except RuntimeError:  # production 未設 SECRET_KEY：視為未登入，不讓帶 cookie 的請求變 500
        parsed = None
    if parsed is None:
        return None
    kind, ident = parsed
    principal: Principal | None = None
    if kind == "member":
        if session.execute(select(member_t.c.id).where(member_t.c.id == ident)).first():
            principal = Principal("member", ident)
    else:
        row = session.execute(select(staff_t.c.role, staff_t.c.status).where(staff_t.c.id == ident)).first()
        if row and row.status == "active":
            principal = Principal("staff", ident, row.role)
    if principal:
        # 同步依賴在執行緒池的 context 副本中執行，contextvar 傳不回中介層，改存 request.state
        request.state.principal = f"{principal.kind}:{principal.id}"
    return principal


def require_principal(principal: Principal | None = Depends(current_principal)) -> Principal:
    if principal is None:
        raise DomainError("UNAUTHENTICATED")
    return principal


# ---- 端點 ----

auth_router = APIRouter(prefix="/auth", tags=["auth"])


class MemberLogin(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class StaffLogin(BaseModel):
    username: str = Field(max_length=50)
    password: str = Field(max_length=128)


class MeResponse(BaseModel):
    kind: Literal["member", "staff"]
    id: int
    role: str | None
    permissions: list[str]


def _me(principal: Principal) -> dict:
    from app.platform.permissions import permissions_of  # 避免循環匯入

    return {"kind": principal.kind, "id": principal.id, "role": principal.role,
            "permissions": permissions_of(principal)}


def _finish_login(request: Request, response: Response, principal: Principal) -> dict:
    settings: Settings = request.app.state.settings
    token = issue_token(principal.kind, principal.id, request.app.state.clock.now(), settings)
    set_session_cookie(response, token, settings)
    return _me(principal)


@auth_router.post("/member/login", response_model=MeResponse)
def member_login(body: MemberLogin, request: Request, response: Response, session: Session = Depends(get_session)):
    row = session.execute(select(member_t.c.id, member_t.c.password_hash).where(member_t.c.email == body.email)).first()
    ok = verify_password(body.password, row.password_hash if row else _DUMMY_HASH)
    if not row or not ok:
        raise DomainError("INVALID_CREDENTIALS")
    return _finish_login(request, response, Principal("member", row.id))


@auth_router.post("/staff/login", response_model=MeResponse)
def staff_login(body: StaffLogin, request: Request, response: Response, session: Session = Depends(get_session)):
    row = session.execute(
        select(staff_t.c.id, staff_t.c.role, staff_t.c.status, staff_t.c.password_hash).where(staff_t.c.username == body.username)
    ).first()
    ok = verify_password(body.password, row.password_hash if row else _DUMMY_HASH)
    if not row or not ok or row.status != "active":
        raise DomainError("INVALID_CREDENTIALS")
    return _finish_login(request, response, Principal("staff", row.id, row.role))


@auth_router.post("/logout", status_code=204)
def logout(response: Response):
    clear_session_cookie(response)
    response.status_code = 204
    return response


@auth_router.get("/me", response_model=MeResponse)
def me(principal: Principal = Depends(require_principal)):
    return _me(principal)
