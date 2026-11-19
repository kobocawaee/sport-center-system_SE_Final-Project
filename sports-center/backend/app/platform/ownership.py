"""本人檢查（Service 層使用）：會員只能存取自己的資料；他人資源一律 404，不洩漏存在性。"""
from app.platform.auth import Principal
from app.platform.errors import DomainError


def ensure_self(principal: Principal, member_id: int) -> None:
    if principal.kind != "member" or principal.id != member_id:
        raise DomainError("NOT_FOUND")


def ensure_own_session(principal: Principal, coach_id: int) -> None:
    """教練版本人檢查（Story 8.7）：只有授課教練本人可存取該場次；其他人（含不存在）一律 404。"""
    if principal.kind != "staff" or principal.role != "coach" or principal.id != coach_id:
        raise DomainError("NOT_FOUND")
