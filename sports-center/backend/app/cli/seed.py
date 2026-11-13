"""seed registry：後續 Epic 以 `@register_seed("名稱")` 追加示範資料。

每個 seed 為 `fn(uow)`，須自行冪等（以自然鍵判斷是否已存在）、不得 commit，依註冊順序執行。
"""
from collections.abc import Callable
from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text

from app.modules.identity.notification_service import NotificationService, has_notifications
from app.platform.auth import hash_password
from app.platform.uow import UnitOfWork

SeedFn = Callable[[UnitOfWork], None]

_registry: list[tuple[str, SeedFn]] = []

# 僅供 dev／demo；production 拒絕執行 seed-demo
DEMO_PASSWORD = "Demo1234"

DEMO_STAFF = [
    ("demo_front_desk", "示範工作人員", "front_desk"),
    ("demo_coach", "示範教練", "coach"),
    ("demo_ops", "示範營運主管", "ops_manager"),
    ("demo_admin", "示範系統管理員", "sys_admin"),
]
DEMO_MEMBER_EMAIL = "demo.member@example.com"


def register_seed(name: str) -> Callable[[SeedFn], SeedFn]:
    def deco(fn: SeedFn) -> SeedFn:
        _registry.append((name, fn))
        return fn

    return deco


def seed_names() -> list[str]:
    return [n for n, _ in _registry]


def run_seeds(uow: UnitOfWork) -> None:
    for _, fn in _registry:
        fn(uow)


@register_seed("staff-and-member")
def _seed_staff_and_member(uow: UnitOfWork) -> None:
    s = uow.session
    for username, name, role in DEMO_STAFF:
        if s.execute(text("SELECT 1 FROM staff WHERE username = :u"), {"u": username}).first():
            continue
        s.execute(
            text(
                "INSERT INTO staff (name, role, phone, username, password_hash, status) "
                "VALUES (:name, :role, '0900000000', :u, :h, 'active')"
            ),
            {"name": name, "role": role, "u": username, "h": hash_password(DEMO_PASSWORD)},
        )
    if not s.execute(text("SELECT 1 FROM member WHERE email = :e"), {"e": DEMO_MEMBER_EMAIL}).first():
        s.execute(
            text(
                "INSERT INTO member (name, birth_date, phone, email, password_hash) "
                "VALUES ('示範會員', DATE '1990-01-01', '0911000000', :e, :h)"
            ),
            {"e": DEMO_MEMBER_EMAIL, "h": hash_password(DEMO_PASSWORD)},
        )


@register_seed("demo-notifications")
def _seed_demo_notifications(uow: UnitOfWork) -> None:
    """示範會員的站內通知（Story 2.9）：涵蓋 7 種 event_type；該會員已有任何通知就略過（冪等）。

    經 `NotificationService` 寫入（`notification` 只由 identity 寫入）；`created_at` 皆為 seed 當下，
    列表同時間以 id 由大到小排序，故最後寫入的最先顯示。
    """

    member_id = uow.session.execute(text("SELECT id FROM member WHERE email = :e"), {"e": DEMO_MEMBER_EMAIL}).scalar()
    if member_id is None or has_notifications(uow, member_id):
        return
    start = uow.now + timedelta(days=7)
    notifier = NotificationService()
    for event_type, payload in [
        ("session_cancelled", {"course_name": "晨間瑜伽", "session_start": start}),
        ("waitlist_cancelled", {"course_name": "羽球入門班", "session_start": start}),
        ("promotion_expired", {"course_name": "飛輪有氧", "session_start": start}),
        ("waitlist_promoted", {"course_name": "晨間瑜伽", "session_start": start, "deadline": uow.now + timedelta(days=1)}),
        ("reservation_venue_closed", {"venue_name": "羽球場B", "reservation_start": start, "reason": "maintenance"}),
        ("violation_recorded", {"reason": "no_show", "source_name": "羽球場A", "occurred_at": uow.now - timedelta(days=1), "total_points": 1}),
        ("suspension_started", {"end_date": uow.now.astimezone(ZoneInfo("Asia/Taipei")).date() + timedelta(days=29)}),
    ]:
        notifier.notify(uow, member_id, event_type, payload)
