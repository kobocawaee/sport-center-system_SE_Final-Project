from fastapi import APIRouter, Request

from app.modules.identity import service
from app.modules.identity.schemas import MemberOut, MemberRegister
from app.platform.errors import ErrorResponse

router = APIRouter(tags=["identity"])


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
