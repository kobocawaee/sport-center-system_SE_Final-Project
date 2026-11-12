"""seed registry：後續 Epic 以 `@register_seed("名稱")` 追加示範資料。

每個 seed 為 `fn(uow)`，須自行冪等（以自然鍵判斷是否已存在）、不得 commit，依註冊順序執行。
"""
from collections.abc import Callable

from sqlalchemy import text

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
