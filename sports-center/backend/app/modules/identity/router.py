from fastapi import APIRouter, Depends, Request, Response

from app.modules.identity import service
from app.modules.identity.staff_router import router as staff_router
from app.modules.identity.schemas import ChangePassword, MemberOut, MemberRegister, MemberUpdate
from app.platform.auth import Principal, issue_token, require_principal, set_session_cookie
from app.platform.errors import ErrorResponse
from app.platform.permissions import require

router = APIRouter(tags=["identity"])
router.include_router(staff_router)


@router.post(
    "/members",
    status_code=201,
    response_model=MemberOut,
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：欄位缺漏或格式不正確"},
        409: {"model": ErrorResponse, "description": "EMAIL_TAKEN：此 Email 已被註冊"},
        422: {"model": ErrorResponse, "description": "WEAK_PASSWORD：密碼不符規則"},
    },
)
def register_member(body: MemberRegister, request: Request):
    """訪客線上註冊（公開端點）。"""
    return service.register_member(request.app.state.engine, request.app.state.clock, body)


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
    response_model=MemberOut,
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
    response_model=MemberOut,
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
