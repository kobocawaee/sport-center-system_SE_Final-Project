"""權限表（FR 1.7）——全系統唯一一份；其他檔案只能呼叫 `require()`／`allows()`，不得另寫權限表。

角色鍵：`member` 與四個員工角色。訪客不在表內（未登入即 401）；`view_occupancy` 為公開功能，路由不需掛 require。
"""
from collections.abc import Callable

from fastapi import Depends

from app.platform.auth import Principal, current_principal
from app.platform.errors import DomainError

M, FD, CO, OM, SA = "member", "front_desk", "coach", "ops_manager", "sys_admin"
ALL = frozenset({M, FD, CO, OM, SA})

PERMISSIONS: dict[str, frozenset[str]] = {
    "view_occupancy": ALL,
    # 個人資料、場地預約、購買會員票券、報名、退費（本人）
    "edit_profile": frozenset({M}),
    "reserve": frozenset({M}),
    "buy_ticket": frozenset({M}),
    "enroll": frozenset({M}),
    "request_refund": frozenset({M}),
    # 代為註冊、會員資料維護、身分別審核
    "register_member": frozenset({FD}),
    "maintain_member": frozenset({FD}),
    "review_category": frozenset({FD}),
    # 櫃台售票、刷卡入場／離場、場地點交
    "sell_ticket": frozenset({FD}),
    "entry_scan": frozenset({FD}),
    "venue_checkin": frozenset({FD}),
    # 代為取消場地預約、代辦會員票券退費（期末）
    "cancel_reservation_for_member": frozenset({FD}),
    "refund_ticket_for_member": frozenset({FD}),
    # 違規紀錄撤銷（期末）
    "revoke_violation": frozenset({FD, OM}),
    # 自己的課表、報名名單、點名（期末）
    "view_own_schedule": frozenset({CO}),
    "view_roster": frozenset({CO}),
    "take_attendance": frozenset({CO}),
    # 價格規則與身分別折扣、票種
    "manage_price": frozenset({OM}),
    "manage_ticket_type": frozenset({OM}),
    # 課程與課程場次、規則參數、營運儀表板（期末）
    "manage_course": frozenset({OM}),
    "manage_rule_params": frozenset({OM}),
    "view_dashboard": frozenset({OM}),
    # 場地維護、員工帳號管理
    "manage_venue": frozenset({SA}),
    "manage_staff": frozenset({SA}),
    # 付款紀錄查詢
    "view_own_payments": frozenset({M}),
    "view_all_payments": frozenset({FD, OM}),
}


def role_key(principal: Principal) -> str:
    return "member" if principal.kind == "member" else (principal.role or "")


def allows(principal: Principal, permission: str) -> bool:
    return role_key(principal) in PERMISSIONS[permission]


def permissions_of(principal: Principal) -> list[str]:
    return sorted(p for p in PERMISSIONS if allows(principal, p))


def require(permission: str) -> Callable[..., Principal]:
    """路由依賴：`Depends(require("manage_venue"))`。訪客 401、無權限 403，皆不帶資料。"""
    if permission not in PERMISSIONS:
        raise ValueError(f"未知的權限鍵：{permission}")

    def dependency(principal: Principal | None = Depends(current_principal)) -> Principal:
        if principal is None:
            raise DomainError("UNAUTHENTICATED")
        if not allows(principal, permission):
            raise DomainError("FORBIDDEN")
        return principal

    # 標記權限鍵（不改行為）：權限矩陣測試從路由依賴樹讀出，不另寫「端點→權限鍵」對照表（Story 2.8）
    dependency.permission = permission  # type: ignore[attr-defined]
    return dependency
