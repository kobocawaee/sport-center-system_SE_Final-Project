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


# 示範場地（Story 4.1）：名稱取自 EXPERIENCE.md Flow（羽球場A／B、健身房／泳池、教室）與 Story 2.9 的示範通知；
# 清單本身 epics 與 EXPERIENCE.md 皆無規定，容量與開放時間為示範值。涵蓋三種使用方式。
DEMO_VENUES = [
    # (name, venue_type, usage_mode, capacity, open_time, close_time)
    ("羽球場A", "羽球場", "reservation", 4, "08:00", "22:00"),
    ("羽球場B", "羽球場", "reservation", 4, "08:00", "22:00"),
    ("桌球室", "桌球室", "reservation", 2, "08:00", "22:00"),  # Story 4.3：epics 指定的預約制示範場地
    ("健身房", "健身房", "entry", 60, "06:00", "22:00"),
    ("泳池", "泳池", "entry", 40, "06:00", "21:00"),
    ("瑜伽教室", "教室", "course", 20, "08:00", "22:00"),
    ("飛輪教室", "教室", "course", 20, "08:00", "22:00"),
]


@register_seed("demo-venues")
def _seed_demo_venues(uow: UnitOfWork) -> None:
    """示範場地：以名稱判斷是否已存在（冪等）；不改動既有場地（含管理員改過的狀態）。"""
    s = uow.session
    for name, venue_type, usage_mode, capacity, open_time, close_time in DEMO_VENUES:
        if s.execute(text("SELECT 1 FROM venue WHERE name = :n"), {"n": name}).first():
            continue
        s.execute(
            text(
                "INSERT INTO venue (name, venue_type, usage_mode, capacity, open_time, close_time, status, created_at) "
                "VALUES (:n, :vt, :um, :c, CAST(:o AS time), CAST(:cl AS time), 'open', :now)"
            ),
            {"n": name, "vt": venue_type, "um": usage_mode, "c": capacity, "o": open_time, "cl": close_time, "now": uow.now},
        )


# 示範價格規則（Story 4.3）：預約制示範場地的平日 200、假日 400，生效日 2026-01-01
DEMO_PRICE_VENUES = ("羽球場A", "羽球場B", "桌球室")
DEMO_PRICES = {"weekday": 200, "holiday": 400}


@register_seed("demo-price-rules")
def _seed_demo_price_rules(uow: UnitOfWork) -> None:
    """示範價格規則：同 (場地, 時段類型, 生效日) 已存在則略過（冪等），不改動既有價格。須在 demo-venues 之後。"""
    s = uow.session
    for name in DEMO_PRICE_VENUES:
        for time_type, price in DEMO_PRICES.items():
            s.execute(
                text(
                    "INSERT INTO price_rule (venue_id, time_type, price, effective_date, created_at) "
                    "SELECT id, :t, :p, DATE '2026-01-01', :now FROM venue WHERE name = :n "
                    "ON CONFLICT ON CONSTRAINT uq_price_rule_venue_type_date DO NOTHING"
                ),
                {"n": name, "t": time_type, "p": price, "now": uow.now},
            )


# 示範票種（Story 5.1）：epics 指定單次票、10 次計次卡、30 天月票三種
DEMO_TICKET_TYPES = [
    # (name, venue_name, kind, uses, valid_days, price)
    ("健身房單次票", "健身房", "single", None, 1, 150),
    ("泳池單次票", "泳池", "single", None, 1, 150),
    ("健身房10次卡", "健身房", "punch_card", 10, 90, 1000),
    ("泳池月票", "泳池", "monthly", None, 30, 1500),
]


@register_seed("demo-ticket-types")
def _seed_demo_ticket_types(uow: UnitOfWork) -> None:
    """示範票種：以名稱判斷是否已存在（冪等），不覆蓋營運主管改過的資料。須在 demo-venues 之後。"""
    s = uow.session
    for name, venue_name, kind, uses, valid_days, price in DEMO_TICKET_TYPES:
        if s.execute(text("SELECT 1 FROM ticket_type WHERE name = :n"), {"n": name}).first():
            continue
        s.execute(
            text(
                "INSERT INTO ticket_type (name, venue_id, kind, uses, valid_days, price, status, created_at) "
                "SELECT :n, id, :k, :u, :d, :p, 'active', :now FROM venue WHERE name = :v ORDER BY id LIMIT 1"
            ),
            {"n": name, "v": venue_name, "k": kind, "u": uses, "d": valid_days, "p": price, "now": uow.now},
        )


# 示範長者會員（Story 10.2）：流程 B 的櫃台售票變體（長者折扣、現場付款）用；身分別直接為 senior，不走申請流程
DEMO_SENIOR_EMAIL = "demo.senior@example.com"


@register_seed("demo-senior-member")
def _seed_demo_senior_member(uow: UnitOfWork) -> None:
    """示範長者會員：以 email 判斷是否已存在（冪等），只新增、不改動既有會員。"""
    s = uow.session
    if s.execute(text("SELECT 1 FROM member WHERE email = :e"), {"e": DEMO_SENIOR_EMAIL}).first():
        return
    s.execute(
        text(
            "INSERT INTO member (name, birth_date, phone, email, password_hash, category) "
            "VALUES ('示範長者', DATE '1955-05-20', '0911000001', :e, :h, 'senior')"
        ),
        {"e": DEMO_SENIOR_EMAIL, "h": hash_password(DEMO_PASSWORD)},
    )
