from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request

from app.modules.identity import staff_service
from app.modules.identity.staff_schemas import StaffCreate, StaffOut, StaffUpdate
from app.platform.auth import Principal
from app.platform.errors import ErrorResponse
from app.platform.permissions import require

router = APIRouter(prefix="/staff", tags=["staff"])

_AUTH = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
    403: {"model": ErrorResponse, "description": "FORBIDDEN：無 manage_staff 權限"},
}


@router.get("", response_model=list[StaffOut], responses=_AUTH)
def list_staff(request: Request, _: Principal = Depends(require("manage_staff"))):
    """員工清單（含已停用者）。"""
    return staff_service.list_staff(request.app.state.engine, request.app.state.clock)


@router.post(
    "",
    status_code=201,
    response_model=StaffOut,
    responses={
        **_AUTH,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：欄位缺漏、角色或帳號格式不正確"},
        409: {"model": ErrorResponse, "description": "USERNAME_TAKEN：此員工帳號已存在"},
        422: {"model": ErrorResponse, "description": "WEAK_PASSWORD：密碼不符規則"},
    },
)
def create_staff(body: StaffCreate, request: Request, _: Principal = Depends(require("manage_staff"))):
    """新增員工（初始密碼由系統管理員輸入）。"""
    return staff_service.create_staff(request.app.state.engine, request.app.state.clock, body)


@router.patch(
    "/{staff_id}",
    response_model=StaffOut,
    responses={
        **_AUTH,
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：含不接受的欄位（如 password）、格式錯誤或空本文"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：員工不存在"},
        422: {"model": ErrorResponse, "description": "LAST_ADMIN：至少需保留一位啟用中的系統管理員"},
    },
)
def update_staff(staff_id: Annotated[int, Path(ge=1, le=2**63 - 1)], body: StaffUpdate, request: Request, _: Principal = Depends(require("manage_staff"))):
    """修改姓名、電話、角色或狀態（`status=disabled` 即停用）；不接受密碼，也沒有刪除端點。"""
    return staff_service.update_staff(request.app.state.engine, request.app.state.clock, staff_id, body)
