from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request

from app.modules.compliance import service
from app.modules.compliance.schemas import RevokeRequest, SuspensionSummaryOut, ViolationListOut, ViolationOut
from app.platform.auth import Principal, require_principal
from app.platform.errors import DomainError, ErrorResponse
from app.platform.permissions import allows, require

router = APIRouter(tags=["compliance"])


def require_violation_viewer(principal: Principal = Depends(require_principal)) -> Principal:
    """會員或具 revoke_violation 者才放行，否則 403；先於查詢參數的格式驗證（Service 層仍以 allows() 分流）。"""
    if principal.kind != "member" and not allows(principal, "revoke_violation"):
        raise DomainError("FORBIDDEN")
    return principal


def require_member_only(principal: Principal = Depends(require_principal)) -> Principal:
    """只有會員放行，員工（任何角色）403。"""
    if principal.kind != "member":
        raise DomainError("FORBIDDEN")
    return principal


@router.get(
    "/violations/summary",
    response_model=SuspensionSummaryOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：員工呼叫（只限會員本人）"},
    },
)
def my_violation_summary(request: Request, principal: Principal = Depends(require_member_only)):
    """會員本人的違規點數與停權結束日（Story 7.4；偏離 epics：不放在 GET /members/me，避免 identity 引用 compliance）。"""
    return service.my_summary(request.app.state.engine, request.app.state.clock, principal)


@router.get(
    "/members/{member_id}/suspension",
    response_model=SuspensionSummaryOut,
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 revoke_violation 權限（會員一律 403，含查自己）"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：會員不存在"},
    },
)
def member_suspension(
    request: Request,
    member_id: Annotated[int, Path(ge=1, le=2**63 - 1, description="會員內部 id")],
    principal: Principal = Depends(require("revoke_violation")),
):
    """員工查會員的違規點數與停權結束日（Story 7.4）。"""
    return service.member_summary(request.app.state.engine, request.app.state.clock, principal, member_id)


@router.get(
    "/violations",
    response_model=ViolationListOut,
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR：會員編號格式錯誤，或員工未帶 member"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：教練／系統管理員，或會員指定他人的 member"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：員工查詢的會員不存在"},
    },
)
def list_violations(
    request: Request,
    principal: Principal = Depends(require_violation_viewer),
    member: Annotated[str | None, Query(pattern=r"^M[0-9]{6}$", description="會員編號；員工必填，會員只能是自己")] = None,
):
    """違規紀錄（含已撤銷，新到舊，不分頁）。會員只看本人；具 revoke_violation 的員工依會員編號查詢。"""
    return service.list_violations(request.app.state.engine, request.app.state.clock, principal, member)


@router.post(
    "/violations/{violation_id}/revoke",
    response_model=ViolationOut,
    responses={
        400: {"model": ErrorResponse, "description": "VALIDATION_ERROR"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：無 revoke_violation 權限"},
        404: {"model": ErrorResponse, "description": "NOT_FOUND：違規不存在"},
        409: {"model": ErrorResponse, "description": "ALREADY_REVOKED：已撤銷"},
        422: {"model": ErrorResponse, "description": "REASON_REQUIRED：原因為空或全空白"},
    },
)
def revoke_violation(
    body: RevokeRequest,
    request: Request,
    violation_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    principal: Principal = Depends(require("revoke_violation")),
):
    """撤銷違規（原因必填）；若屬於目前停權的觸發違規，同交易取消該停權。不發通知。"""
    return service.revoke_violation(request.app.state.engine, request.app.state.clock, principal, violation_id, body.reason)
