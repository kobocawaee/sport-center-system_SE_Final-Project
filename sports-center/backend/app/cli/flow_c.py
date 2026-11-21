"""`seed-flow-c`：流程 C（課程候補、取消遞補、缺席停權、退費）的展示資料（Story 10.3）。

依目前時鐘（`uow.now`，dev 時鐘由 main 傳入）建立，台北日期必須是 2026-11-05，否則拒絕且不寫入；可重複執行。

資料說明（展示時被問到請照實回答）：
- **有付款紀錄**（一律經 `payments.pay` 產生，不直接寫 `payment`）：S1 的 A、D 兩位 `enrolled` 報名（各 500）、D 與 E 的 10 次卡（各 1000）。
- **沒有付款紀錄**：D 過去兩場的 `absent` 報名（歷史資料，供兩筆舊違規指向真實來源，不參與退款）、候補者 C（流程中才付款）。
- **E 的計次卡剩 5 次是展示資料預先設定**：購買後 seed 直接把 `remaining_uses` 設為 5，沒有對應的入場紀錄；
  退費金額只依付款、剩餘與總次數、手續費計算（450），不看入場紀錄。這是唯一一處直接改狀態。
"""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text

from app.cli.errors import CliError
from app.modules.access.payable import MemberTicketSource
from app.modules.compliance import public as compliance
from app.modules.courses.payable import EnrollmentSource
from app.modules.identity.notification_service import NotificationService
from app.modules.payments import service as payments
from app.modules.payments.source import register_source_if_absent
from app.platform.auth import Principal, hash_password
from app.platform.clock import taipei_date
from app.platform.notify import register_notifier
from app.platform.uow import UnitOfWork

_TAIPEI = ZoneInfo("Asia/Taipei")
FLOW_C_DATE = date(2026, 11, 5)
PASSWORD = "Demo1234"
COURSE_NAME = "晨間瑜伽"
CLASSROOM = "瑜伽教室"
COACH_USERNAME = "demo_coach"
GYM_TICKET_TYPE = "健身房10次卡"
SEAT_LIMIT = 2
PRICE = 500
CARD_REMAINING = 5  # E 的計次卡展示用剩餘次數（見模組說明）

S1_START = datetime(2026, 11, 7, 14, 0, tzinfo=_TAIPEI)
PAST_STARTS = (datetime(2026, 11, 3, 14, 0, tzinfo=_TAIPEI), datetime(2026, 11, 4, 14, 0, tzinfo=_TAIPEI))

# (代號, email, 姓名, 電話)
MEMBERS = {
    "A": ("demo.flowc.a@example.com", "林小雅", "0933000001"),
    "C": ("demo.flowc.c@example.com", "張志豪", "0933000003"),
    "D": ("demo.flowc.d@example.com", "李大同", "0933000004"),
    "E": ("demo.flowc.e@example.com", "陳美玲", "0933000005"),
}


def _member(s, key: str, password_hash: str) -> int:
    email, name, phone = MEMBERS[key]
    found = s.execute(text("SELECT id FROM member WHERE email = :e"), {"e": email}).scalar()
    if found is not None:
        return found
    return s.execute(
        text(
            "INSERT INTO member (name, birth_date, phone, email, password_hash) "
            "VALUES (:n, DATE '1990-01-01', :p, :e, :h) RETURNING id"
        ),
        {"n": name, "p": phone, "e": email, "h": password_hash},
    ).scalar_one()


def _session(s, course_id: int, classroom_id: int, coach_id: int, start: datetime, now: datetime) -> int:
    return s.execute(
        text(
            "INSERT INTO course_session (course_id, classroom_id, coach_id, session_date, start_at, end_at, status, created_at) "
            "VALUES (:c, :r, :co, :d, :s, :e, 'open', :now) RETURNING id"
        ),
        {"c": course_id, "r": classroom_id, "co": coach_id, "d": start.date(), "s": start,
         "e": start + timedelta(hours=1), "now": now},
    ).scalar_one()


def seed_flow_c(uow: UnitOfWork) -> str:
    """回傳給操作者看的訊息；規則錯誤拋 `CliError`（此時尚未寫入任何資料）。"""
    s = uow.session
    if taipei_date(uow.now) != FLOW_C_DATE:
        raise CliError(
            f"流程 C 的展示資料必須在 {FLOW_C_DATE.isoformat()} 建立（目前 dev 時鐘為 {uow.now.astimezone(_TAIPEI):%Y-%m-%d %H:%M}）；"
            "請先把時間控制面板設到 2026-11-05 10:00 再執行"
        )
    classroom = s.execute(
        text("SELECT id, capacity FROM venue WHERE name = :n AND usage_mode = 'course'"), {"n": CLASSROOM}
    ).mappings().first()
    coach_id = s.execute(
        text("SELECT id FROM staff WHERE username = :u AND role = 'coach' AND status = 'active'"), {"u": COACH_USERNAME}
    ).scalar()
    ticket_type = s.execute(text("SELECT id FROM ticket_type WHERE name = :n"), {"n": GYM_TICKET_TYPE}).scalar()
    if classroom is None or coach_id is None or ticket_type is None:
        raise CliError("找不到瑜伽教室、示範教練或「健身房10次卡」；請先執行 seed-demo")
    if s.execute(text("SELECT 1 FROM course WHERE name = :n"), {"n": COURSE_NAME}).first():
        # 課程在、示範會員 A 卻不在：不是本 seed 建的（手動建過同名課程，或資料被清過一半），不能當成已就緒
        if s.execute(text("SELECT 1 FROM member WHERE email = :e"), {"e": MEMBERS["A"][0]}).first() is None:
            raise CliError(
                f"已有同名課程「{COURSE_NAME}」，但示範資料不完整（找不到 {MEMBERS['A'][0]}）；"
                "請改用乾淨資料庫（flow-a.md 0-3 或 0-4）後再執行 seed-demo 與 seed-flow-c"
            )
        return f"流程 C 的展示資料已就緒（課程「{COURSE_NAME}」已存在），不重複建立"

    # 付款來源在 api 啟動時註冊；CLI 是另一個行程，需自行註冊（已註冊則保留）
    register_source_if_absent("member_ticket", MemberTicketSource())
    register_source_if_absent("enrollment", EnrollmentSource())
    register_notifier(NotificationService())  # D 的兩筆舊違規也要有站內通知（與 api 相同的實作）

    password_hash = hash_password(PASSWORD)
    ids = {k: _member(s, k, password_hash) for k in MEMBERS}
    course_id = s.execute(
        text(
            "INSERT INTO course (name, coach_id, classroom_id, seat_limit, price, description, status, created_at) "
            "VALUES (:n, :co, :r, :seat, :price, NULL, 'active', :now) RETURNING id"
        ),
        {"n": COURSE_NAME, "co": coach_id, "r": classroom["id"], "seat": SEAT_LIMIT, "price": PRICE, "now": uow.now},
    ).scalar_one()
    s1 = _session(s, course_id, classroom["id"], coach_id, S1_START, uow.now)
    past = [_session(s, course_id, classroom["id"], coach_id, start, uow.now) for start in PAST_STARTS]

    def member(key: str) -> Principal:
        return Principal(kind="member", id=ids[key])

    # S1 名額 2：A、D 經付款核心報名（有付款紀錄）；C 留給流程中報名而得 SESSION_FULL
    for key in ("A", "D"):
        payments.pay(uow, member(key), "enrollment", s1, "online_sim", f"seed-flow-c-s1-{key.lower()}")
    # D、E 的 10 次卡（有付款紀錄）
    for key in ("D", "E"):
        payments.pay(uow, member(key), "member_ticket", ticket_type, "online_sim", f"seed-flow-c-card-{key.lower()}")
    # E 的卡片剩餘次數為展示資料預先設定：沒有入場紀錄（唯一一處直接改狀態）
    s.execute(
        text("UPDATE member_ticket SET remaining_uses = :r WHERE member_id = :m"),
        {"r": CARD_REMAINING, "m": ids["E"]},
    )
    # D 過去兩場缺席（歷史資料，無付款紀錄）→ 2 點未撤銷違規、未達門檻不停權
    for session_id, start in zip(past, PAST_STARTS):
        enrollment_id = s.execute(
            text(
                "INSERT INTO enrollment (member_id, session_id, status, enrolled_at, amount_payable) "
                "VALUES (:m, :s, 'absent', :now, NULL) RETURNING id"
            ),
            {"m": ids["D"], "s": session_id, "now": uow.now},
        ).scalar_one()
        compliance.record_violation(
            uow, ids["D"], "enrollment", enrollment_id, "absent", uow.now, source_name=COURSE_NAME, occurred_at=start
        )
    return (
        "流程 C 展示資料已就緒：課程「晨間瑜伽」S1＝2026-11-07 14:00（名額 2，A、D 已報名並付款）；"
        "會員 A、C、D、E（密碼 Demo1234）。"
        "（展示專用資料：D 過去兩場缺席無付款紀錄；E 的計次卡剩 5 次是預先設定、沒有入場紀錄，退費只依剩餘次數計算）"
    )
