from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from app.modules.identity import service
from app.modules.identity.application_router import router as application_router
from app.modules.identity.notification_router import router as notification_router
from app.modules.identity.staff_router import coaches_router
from app.modules.identity.staff_router import router as staff_router
from app.modules.identity.schemas import (
    ChangePassword, InitialPassword, MemberMeOut, MemberOut, MemberProvisioned, MemberRegister, MemberStaffUpdate, MemberUpdate,
)
from app.platform.auth import Principal, current_principal, issue_token, require_principal, set_session_cookie
from app.platform.errors import DomainError, ErrorResponse
from app.platform.permissions import require

router = APIRouter(tags=["identity"])
router.include_router(staff_router)
router.include_router(coaches_router)
router.include_router(application_router)
router.include_router(notification_router)

_AUTH = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：無 maintain_member 權限"},
}
_NO_STORE = {"Cache-Control": "no-store"}  # 含初始密碼的回應不可被快取


@router.post(
    "/members",
    status_code=201,
    response_model=MemberProvisioned | MemberOut,
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：欄位缺漏或格式不正確；訪客缺密碼、代註冊帶密碼亦同"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：已登入的會員或無 register_member 的員工"},
        409: {"model": ErrorResponse, "description": "EMAIL_TAKEN：此 Email 已被註冊"},
        422: {"model": ErrorResponse, "description": "WEAK_PASSWORD：密碼不符規則（訪客自註冊）"},
    },
)
def register_member(
    body: MemberRegister,
    request: Request,
    response: Response,
    principal: Principal | None = Depends(current_principal),
):
    """訪客自行註冊（密碼自填）；具 register_member 的工作人員代註冊（不收密碼，回傳僅顯示一次的初始密碼）。"""
    out = service.register_member(request.app.state.engine, request.app.state.clock, principal, body)
    if "initial_password" in out:
        response.headers.update(_NO_STORE)
    return out


@router.get(
    "/members",
    response_model=list[MemberOut],
    responses={**_AUTH, 400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：q 缺漏或為空白"}},
)
def search_members(
    request: Request,
    q: Annotated[str, Query(max_length=50)],
    _: Principal = Depends(require("maintain_member")),
):
    """工作人員查詢會員：會員編號完全比對、姓名部分比對、電話比對；最多 20 筆。"""
    q = q.strip()
    if not q or "\x00" in q:  # PostgreSQL 文字欄位不能含 NUL，否則查詢會 500
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "q", "reason": "不可為空白或含不合法字元"}]})
    return service.search_members(request.app.state.engine, request.app.state.clock, q)


@router.post(
    "/auth/change-password",
    status_code=204,
    tags=["auth"],
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        422: {"model": ErrorResponse, "description": "WRONG_OLD_PASSWORD 或 WEAK_PASSWORD"},
    },
)
def change_password(
    body: ChangePassword, request: Request, response: Response, principal: Principal = Depends(require_principal)
):
    """已登入的會員或員工改自己的密碼。成功後舊 token 全部失效，本次 session 換發新 token。"""
    changed_at = service.change_password(
        request.app.state.engine, request.app.state.clock, principal, body.old_password, body.new_password
    )
    set_session_cookie(response, issue_token(principal.kind, principal.id, changed_at, request.app.state.settings), request.app.state.settings)


@router.get(
    "/members/me",
    response_model=MemberMeOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：非會員"},
    },
)
def get_me(request: Request, principal: Principal = Depends(require("edit_profile"))):
    """會員查看自己的資料（頁首與 QR 頁共用）。"""
    return service.get_me(request.app.state.engine, request.app.state.clock, principal)


@router.patch(
    "/members/me",
    response_model=MemberMeOut,
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：格式不正確或未提供任何欄位"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：非會員"},
        409: {"model": ErrorResponse, "description": "EMAIL_TAKEN：此 Email 已被使用"},
        422: {"model": ErrorResponse, "description": "FIELD_NOT_EDITABLE：含姓名或生日"},
    },
)
def update_me(body: MemberUpdate, request: Request, principal: Principal = Depends(require("edit_profile"))):
    """會員修改自己的電話與 Email（姓名與生日不可改）。"""
    return service.update_me(request.app.state.engine, request.app.state.clock, principal, body)


# 含 {member_id} 的路徑放在 /members/me 之後，避免蓋過它
_MemberId = Annotated[int, Path(ge=1, le=2**63 - 1)]


@router.patch(
    "/members/{member_id}",
    response_model=MemberOut,
    responses={
        **_AUTH,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：含不接受的欄位（Email、密碼等）、格式錯誤或空本文"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：會員不存在"},
    },
)
def update_member(
    member_id: _MemberId, body: MemberStaffUpdate, request: Request, _: Principal = Depends(require("maintain_member"))
):
    """工作人員修改姓名、生日、電話；不能改 Email 與密碼，也沒有刪除或停用會員的端點。"""
    return service.update_member(request.app.state.engine, request.app.state.clock, member_id, body)


@router.post(
    "/members/{member_id}/reset-password",
    response_model=InitialPassword,
    responses={**_AUTH, 404: {"model": ErrorResponse, "description": "NOT_FOUND：會員不存在"}},
)
def reset_member_password(
    member_id: _MemberId, request: Request, response: Response, _: Principal = Depends(require("maintain_member"))
):
    """重設會員密碼：回傳新初始密碼（只顯示這一次）；該會員既有的登入立即失效。"""
    response.headers.update(_NO_STORE)
    password = service.reset_member_password(request.app.state.engine, request.app.state.clock, member_id)
    return {"initial_password": password}
