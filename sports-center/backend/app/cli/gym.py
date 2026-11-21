"""`seed-full-gym`：把健身房在場人數補到 59 人（Story 10.2 流程 B 的滿場展示）。

**展示專用資料**：這些票券沒有付款紀錄（不寫 `payment`），所以不計入營收，也不能拿來示範退費。
依目前時鐘（`uow.now`，dev 時鐘由 main 傳入）建立；可重複執行，只補到目標人數、不超過。
"""
from datetime import timedelta

from sqlalchemy import text

from app.cli.errors import CliError
from app.domain.entry_rules import is_open
from app.platform.auth import hash_password
from app.platform.clock import taipei_date
from app.platform.uow import UnitOfWork

GYM_NAME = "健身房"
GYM_TICKET_TYPE = "健身房10次卡"
TARGET_INSIDE = 59
GYM_MEMBER_PASSWORD = "Demo1234"


def gym_member_email(n: int) -> str:
    return f"demo.gym{n:02d}@example.com"


def seed_full_gym(uow: UnitOfWork) -> str:
    """回傳給操作者看的結果訊息；規則錯誤拋 `CliError`（此時尚未寫入任何資料）。"""
    s = uow.session
    venue = s.execute(
        text("SELECT id, status, open_time, close_time FROM venue WHERE name = :n AND usage_mode = 'entry'"),
        {"n": GYM_NAME},
    ).mappings().first()
    ticket_type = s.execute(
        text("SELECT id, uses, valid_days, price FROM ticket_type WHERE name = :n"), {"n": GYM_TICKET_TYPE}
    ).mappings().first()
    if venue is None or ticket_type is None:
        raise CliError("找不到健身房或「健身房10次卡」；請先執行 seed-demo")
    if venue["status"] != "open" or not is_open(uow.now, venue["open_time"], venue["close_time"]):
        raise CliError(
            f"目前時間不在健身房開放時間內（{venue['open_time']:%H:%M}–{venue['close_time']:%H:%M}）；"
            "請先把時間控制面板設到開放時間內再執行"
        )

    # 鎖 venue 列：與入場同一把鎖，補人期間不會被並行入場改變人數
    s.execute(text("SELECT id FROM venue WHERE id = :v FOR UPDATE"), {"v": venue["id"]})
    inside = s.execute(
        text("SELECT count(*) FROM entry WHERE venue_id = :v AND exit_at IS NULL"), {"v": venue["id"]}
    ).scalar_one()
    if inside >= TARGET_INSIDE:
        return f"健身房已有 {inside} 人在場，不需補人（目標 {TARGET_INSIDE} 人）"

    password_hash = hash_password(GYM_MEMBER_PASSWORD)  # 59 人共用同一個雜湊，避免重複運算
    today = taipei_date(uow.now)
    added = 0
    for n in range(1, TARGET_INSIDE + 1):
        if inside + added >= TARGET_INSIDE:
            break
        email = gym_member_email(n)
        member_id = s.execute(text("SELECT id FROM member WHERE email = :e"), {"e": email}).scalar()
        if member_id is None:
            member_id = s.execute(
                text(
                    "INSERT INTO member (name, birth_date, phone, email, password_hash) "
                    "VALUES (:name, DATE '1990-01-01', :phone, :e, :h) RETURNING id"
                ),
                {"name": f"示範健身會員{n:02d}", "phone": f"0922{n:06d}", "e": email, "h": password_hash},
            ).scalar_one()
        elif s.execute(
            text("SELECT 1 FROM entry WHERE member_id = :m AND venue_id = :v AND exit_at IS NULL"),
            {"m": member_id, "v": venue["id"]},
        ).first():
            continue  # 已在場
        ticket_id = s.execute(
            text(
                "SELECT id FROM member_ticket_effective(:today) WHERE member_id = :m AND venue_id = :v "
                "AND effective_status = 'active' ORDER BY id LIMIT 1"
            ),
            {"today": today, "m": member_id, "v": venue["id"]},
        ).scalar()
        if ticket_id is None:
            uses = ticket_type["uses"]
            ticket_id = s.execute(
                text(
                    "INSERT INTO member_ticket (member_id, ticket_type_id, venue_id, kind, total_uses, remaining_uses, "
                    "start_date, end_date, status, amount_payable, created_at) "
                    "VALUES (:m, :t, :v, 'punch_card', :uses, :remaining, :start, :end, 'active', :price, :now) RETURNING id"
                ),
                {
                    "m": member_id, "t": ticket_type["id"], "v": venue["id"], "uses": uses, "remaining": uses - 1,
                    "start": today, "end": today + timedelta(days=ticket_type["valid_days"] - 1),
                    "price": ticket_type["price"], "now": uow.now,
                },
            ).scalar_one()
        s.execute(
            text("INSERT INTO entry (member_id, member_ticket_id, venue_id, entry_at) VALUES (:m, :t, :v, :at)"),
            {"m": member_id, "t": ticket_id, "v": venue["id"], "at": uow.now},
        )
        added += 1
    return (
        f"已補 {added} 人在場，健身房現在 {inside + added} 人在場。"
        "（展示專用資料：這些票券沒有付款紀錄，不計入營收，也不能拿來示範退費）"
    )
