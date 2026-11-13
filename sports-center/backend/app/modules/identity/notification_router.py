from fastapi import APIRouter, Depends, Request

from app.modules.identity import notification_service
from app.modules.identity.schemas import NotificationOut
from app.platform.auth import Principal, require_principal
from app.platform.errors import DomainError, ErrorResponse

router = APIRouter(tags=["notifications"])


@router.get(
    "/notifications/me",
    response_model=list[NotificationOut],
    responses={
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED：未登入"},
        403: {"model": ErrorResponse, "description": "FORBIDDEN：非會員（員工）"},
    },
)
def list_my_notifications(request: Request, principal: Principal = Depends(require_principal)):
    """會員查看自己的站內通知，新到舊（最新 200 則）。只有會員可用：依身分分流，不使用權限鍵。"""
    if principal.kind != "member":
        raise DomainError("FORBIDDEN")
    return notification_service.list_my_notifications(request.app.state.engine, request.app.state.clock, principal.id)
