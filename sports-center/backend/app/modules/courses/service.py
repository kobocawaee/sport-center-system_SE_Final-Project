"""課程維護與報名的入口 Service（Story 8.1～8.3）。"""
from zoneinfo import ZoneInfo

from datetime import date, timedelta

from sqlalchemy import Engine

from app.modules.courses import repository as repo
from app.domain.refund import session_refund
from app.domain.reservation_rules import to_taipei
from app.domain.time_slots import within_venue_hours
from app.modules.courses.schemas import CourseCreate, CourseUpdate, SessionCreate
from app.modules.compliance import public as compliance
from app.modules.courses.payable import is_full, lock_and_check_enrollable, member_amount
from app.modules.identity import public as identity
from app.modules.payments import service as payments
from app.modules.venues import public as venues
from app.platform.auth import Principal
from app.platform.clock import Clock, taipei_date
from app.platform.errors import DomainError
from app.platform.ownership import ensure_own_session, ensure_self
from app.platform.permissions import allows
from app.platform.uow import UnitOfWork, open_uow

_TAIPEI = ZoneInfo("Asia/Taipei")
_ROLL_CALL_LEAD = timedelta(minutes=30)  # 點名窗口：開始前 30 分鐘起（Story 8.8，epics 固定值）


def _roll_call_window(start_at, now) -> str | None:
    """回 None 表示可點名；否則 `ROLL_CALL_NOT_OPEN`／`ROLL_CALL_CLOSED`。窗口至開始日當天台北 23:59:59。"""
    if now < start_at - _ROLL_CALL_LEAD:
        return "ROLL_CALL_NOT_OPEN"
    start_day = to_taipei(start_at).date()
    if to_taipei(now).date() > start_day:
        return "ROLL_CALL_CLOSED"
    return None


def _check_coach(uow: UnitOfWork, coach_id: int) -> None:
    coach = identity.get_staff_brief(uow, coach_id)
    if coach is None or coach["role"] != "coach" or coach["status"] != "active":
        raise DomainError("INVALID_COACH")


def _get_classroom(uow: UnitOfWork, classroom_id: int) -> dict:
    """教室須存在且為課程制（`usage_mode=course`）。教室狀態（維修／停用）不擋。"""
    venue = venues.get_venue(uow, classroom_id)
    if venue is None:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "classroom_id", "reason": "教室不存在"}]})
    if venue["usage_mode"] != "course":
        raise DomainError("COURSE_VENUE_NOT_CLASSROOM")
    return venue


def _check_seat_limit(seat_limit: int, classroom: dict) -> None:
    if seat_limit > classroom["capacity"]:
        raise DomainError("SEAT_LIMIT_EXCEEDS_CAPACITY")


def list_courses(engine: Engine, clock: Clock) -> list[dict]:
    with open_uow(engine, clock) as uow:
        return repo.list_courses(uow.session)


def create_course(engine: Engine, clock: Clock, data: CourseCreate) -> dict:
    values = data.model_dump()
    with open_uow(engine, clock) as uow:
        _check_coach(uow, values["coach_id"])
        classroom = _get_classroom(uow, values["classroom_id"])
        _check_seat_limit(values["seat_limit"], classroom)
        new_id = repo.insert_course(uow.session, values, uow.now)
        return repo.get_course(uow.session, new_id)


def _conflict_details(uow: UnitOfWork, course_id: int, coach_id: int, classroom_id: int) -> dict:
    items = repo.find_conflicts(uow.session, course_id, coach_id, classroom_id, uow.now)
    return {
        "context": "course_update",
        "sessions": [
            {
                "id": r["id"],
                "course_id": r["course_id"],
                "course_name": r["course_name"],
                "start_at": r["start_at"].astimezone(_TAIPEI).isoformat(),
                "end_at": r["end_at"].astimezone(_TAIPEI).isoformat(),
                "reason": r["reason"],
            }
            for r in items
        ],
    }


def _lock_schedule(uow: UnitOfWork, coach_ids: set[int], classroom_ids: set[int]) -> None:
    """排程鎖：先鎖教練（staff、id 由小到大），再鎖教室（venue、id 由小到大）。呼叫前須已鎖課程列。

    鎖順序固定 course → staff → venue。教練／教室時段的 EXCLUDE 約束會讓同教練（教室）的並行寫入互相等待而死結
    （Story 4.5 同類），所以寫 `course_session` 前先讓相關請求在這裡排隊；
    改教練／教室要「舊＋新」都鎖，否則兩門課互換教練時雙方鎖的是不同列、不排隊，仍會互等對方的舊場次。
    """
    for coach_id in sorted(coach_ids):
        identity.lock_staff(uow, coach_id)
    for classroom_id in sorted(classroom_ids):
        venues.get_venue(uow, classroom_id, for_update=True)


def update_course(engine: Engine, clock: Clock, course_id: int, data: CourseUpdate) -> dict:
    """先鎖課程列，再以合併後的值檢查；改教練或教室時同交易同步未來 open 場次，衝突整筆拒絕。

    教練、教室只在「有改」時才檢查（避免教練日後停用，改價格也被擋）；名額在名額或教室有改時檢查。
    有改教練或教室時，鎖完課程列後先鎖舊＋新教練、舊＋新教室（`_lock_schedule`），再做檢查與同步。
    """
    changes = {f: getattr(data, f) for f in data.model_fields_set}
    with open_uow(engine, clock) as uow:
        current = repo.get_course(uow.session, course_id, for_update=True)
        if current is None:
            raise DomainError("NOT_FOUND")
        after = {**current, **changes}
        if after["coach_id"] != current["coach_id"] or after["classroom_id"] != current["classroom_id"]:
            _lock_schedule(
                uow,
                {current["coach_id"], after["coach_id"]},
                {current["classroom_id"], after["classroom_id"]},
            )
        if "coach_id" in changes:
            _check_coach(uow, after["coach_id"])
        if "classroom_id" in changes:
            classroom = _get_classroom(uow, after["classroom_id"])
        else:
            classroom = venues.get_venue(uow, after["classroom_id"])
        if "classroom_id" in changes or "seat_limit" in changes:
            _check_seat_limit(after["seat_limit"], classroom)
        repo.update_course(uow.session, course_id, changes)
        if after["coach_id"] != current["coach_id"] or after["classroom_id"] != current["classroom_id"]:
            if not repo.sync_future_sessions(uow.session, course_id, after["coach_id"], after["classroom_id"], uow.now):
                raise DomainError(
                    "COURSE_SCHEDULE_CONFLICT",
                    _conflict_details(uow, course_id, after["coach_id"], after["classroom_id"]),
                )
        return repo.get_course(uow.session, course_id)


def _overlap_details(uow: UnitOfWork, coach_id: int, classroom_id: int, start_at, end_at) -> dict:
    """排定場次衝突：不帶 `context`（前端用「請調整場次時間後再儲存。」）。"""
    items = repo.find_overlaps(uow.session, coach_id, classroom_id, start_at, end_at)
    return {
        "sessions": [
            {
                "id": r["id"],
                "course_id": r["course_id"],
                "course_name": r["course_name"],
                "start_at": r["start_at"].astimezone(_TAIPEI).isoformat(),
                "end_at": r["end_at"].astimezone(_TAIPEI).isoformat(),
                "reason": r["reason"],
            }
            for r in items
        ]
    }


def create_session(engine: Engine, clock: Clock, course_id: int, data: SessionCreate) -> dict:
    """先鎖課程列（與 PATCH /courses 同序），再鎖該課程目前的教練與教室，檢查營業時間與是否已過去，再寫入；EXCLUDE 違反轉 409。"""
    start, end = to_taipei(data.start_at), to_taipei(data.end_at)
    if end <= start:  # schema 驗證在一方無時區時會略過比較，換算成台北時間後再擋一次
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "end_at", "reason": "結束時間須晚於開始時間"}]})
    with open_uow(engine, clock) as uow:
        course = repo.get_course(uow.session, course_id, for_update=True)
        if course is None:
            raise DomainError("NOT_FOUND")
        _lock_schedule(uow, {course["coach_id"]}, {course["classroom_id"]})  # 與 PATCH 同序：course → staff → venue
        room = venues.get_venue(uow, course["classroom_id"])
        within_venue_hours(start, end, room["open_time"], room["close_time"])
        if start <= uow.now:
            raise DomainError("SLOT_IN_PAST")
        new_id = repo.insert_session(uow.session, course, start.date(), start, end, uow.now)
        if new_id is None:
            raise DomainError(
                "COURSE_SCHEDULE_CONFLICT",
                _overlap_details(uow, course["coach_id"], course["classroom_id"], start, end),
            )
        return repo.get_session(uow.session, new_id)


def list_sessions(
    engine: Engine, clock: Clock, principal: Principal, *, status: str | None, date_from: date | None,
    date_to: date | None, course_id: int | None,
) -> list[dict]:
    """依身分分流（只用 `allows()`）：manage_course 看全部並附人數；會員只看可報名的場次，篩選參數無效、不回人數。"""
    with open_uow(engine, clock) as uow:
        if allows(principal, "manage_course"):
            return repo.list_sessions(
                uow.session, status=status, date_from=date_from, date_to=date_to, course_id=course_id, now=uow.now
            )
        if not allows(principal, "enroll"):
            raise DomainError("FORBIDDEN")
        cutoff = int(uow.rules.get("waitlist_cutoff_hours"))
        items = repo.list_open_sessions_for_member(uow.session, uow.now, cutoff)
        positions = repo.my_waitlist_positions(uow.session, principal.id, [r["id"] for r in items])
        mine = repo.my_active_enrollment_statuses(uow.session, principal.id, [r["id"] for r in items])
        for r in items:
            r["amount_payable"] = member_amount(uow, principal.id, r.pop("price"))
            r["already_enrolled"] = r["id"] in mine
            r["my_enrollment_status"] = mine.get(r["id"])
            r["waitlist_open"] = r["remaining_seats"] == 0 and r["start_at"] - uow.now > timedelta(hours=cutoff)
            r["my_waitlist_position"] = positions.get(r["id"])
            r["waitlist_cutoff_hours"] = cutoff
        return items


def join_waitlist(engine: Engine, clock: Clock, principal: Principal, session_id: int) -> dict:
    """額滿時加入候補（不付款）。前段檢查與付款報名共用；有名額 → `SESSION_NOT_FULL`；
    距開始 <= 截止小時（含剛好）→ `WAITLIST_CLOSED`。"""
    with open_uow(engine, clock) as uow:
        member_id, s = lock_and_check_enrollable(uow, principal, session_id)
        if not is_full(uow, s):  # 額滿＝占用＋有效候補 >= 名額（Story 8.6：空位保留給候補，候補照常可排隊）
            raise DomainError("SESSION_NOT_FULL")
        cutoff = int(uow.rules.get("waitlist_cutoff_hours"))
        if s["start_at"] - uow.now <= timedelta(hours=cutoff):
            raise DomainError("WAITLIST_CLOSED", {"waitlist_cutoff_hours": cutoff})
        new_id = repo.insert_enrollment(uow.session, member_id, session_id, "waitlisted", None, uow.now)
        if new_id is None:  # partial unique 為最終防線
            raise DomainError("ALREADY_ENROLLED")
        return {
            "enrollment_id": new_id, "session_id": session_id, "status": "waitlisted",
            "position": repo.waitlist_position(uow.session, new_id),
        }


def lock_waitlist_members(uow: UnitOfWork, session_id: int, extra_ids: set[int] | frozenset[int] = frozenset()) -> set[int]:
    """遞補前置（Story 8.6）：無鎖讀出場次的候補會員，連同 `extra_ids` 依 member_id 升冪鎖定，回傳實際鎖到的會員 id。

    必須在鎖場次**之前**呼叫（鎖順序 member → course_session → enrollment，不在持有場次鎖時再鎖會員）；
    之後 `promote_waitlist` 只處理已鎖的候補者，遇到未鎖者（鎖後才加入候補的人）即停止，留給補掃 job。
    """
    ids = set(repo.list_waitlisted_member_ids(uow.session, session_id)) | set(extra_ids)
    locked: set[int] = set()
    for member_id in sorted(ids):
        if identity.lock_member(uow, member_id):
            locked.add(member_id)
    return locked


def promote_waitlist(uow: UnitOfWork, session_id: int, locked_members: set[int]) -> int:
    """名額釋出後依候補順位遞補，回傳被改為 `pending_payment` 的人數。呼叫端須已鎖場次（且先呼叫 `lock_waitlist_members`）。

    僅在場次 open 且 `start_at − now > waitlist_cutoff_hours`（剛好等於不遞補）時進行；有空位且有候補就逐一取 `(enrolled_at, id)` 第 1 位：
    停權中 → `cancelled`（不記點、不通知）續下一位；否則 `pending_payment`、`payment_deadline = min(now + 繳費期限, start_at)`、
    `amount_payable` 依遞補當下身分別折扣、通知 `waitlist_promoted`。輪到未鎖的候補者即停止（座位留給補掃 job）。
    """
    s = repo.get_session_for_enroll(uow.session, session_id)
    if s is None or s["status"] != "open":
        return 0
    cutoff = int(uow.rules.get("waitlist_cutoff_hours"))
    if s["start_at"] - uow.now <= timedelta(hours=cutoff):
        return 0
    free = s["seat_limit"] - repo.count_occupied(uow.session, session_id)
    promoted = 0
    today = taipei_date(uow.now)
    while free > 0:
        w = repo.first_waitlisted(uow.session, session_id)
        if w is None or w["member_id"] not in locked_members:
            break
        if compliance.active_suspension(uow, w["member_id"], today) is not None:
            repo.cancel_enrollment(uow.session, w["id"])  # 停權中：取消、不記點、不通知，續下一位
            continue
        deadline = min(uow.now + timedelta(hours=int(uow.rules.get("payment_deadline_hours"))), s["start_at"])
        repo.promote_enrollment(uow.session, w["id"], deadline, member_amount(uow, w["member_id"], s["price"]))
        uow.notifier.notify(
            uow, w["member_id"], "waitlist_promoted",
            {"course_name": s["course_name"], "session_start": s["start_at"], "deadline": deadline},
        )
        free -= 1
        promoted += 1
    return promoted


def cancel_enrollment(engine: Engine, clock: Clock, principal: Principal, enrollment_id: int) -> dict:
    """會員取消自己的報名（Story 8.5）。路由已擋掉無 `enroll` 者（員工 403、訪客 401）。

    他人的報名 404（先於任何鎖）；鎖順序 member → course_session → enrollment（與報名、停課一致）。
    鎖完才判定：狀態不是有效報名 → `ENROLLMENT_NOT_CANCELLABLE`（先於已開始，`attended`／`absent` 必然已開始）；
    場次已開始 → `SESSION_STARTED`。`enrolled` 依 `session_cancel_refund_hours_before` 全額或不退款，取消與退款同一交易。
    重送時狀態已是 `cancelled`，回 `ENROLLMENT_NOT_CANCELLABLE`，不另用 Idempotency-Key。停權中仍可取消。
    取消 `enrolled`／`pending_payment` 後同交易遞補（Story 8.6）；鎖會員改由 `lock_waitlist_members`（本人＋候補者，依 member_id 升冪），
    再鎖場次，不在持有場次鎖時再鎖會員。取消 `waitlisted` 不觸發遞補。
    """
    with open_uow(engine, clock) as uow:
        peek = repo.get_enrollment(uow.session, enrollment_id)
        if peek is None:
            raise DomainError("NOT_FOUND")
        ensure_self(principal, peek["member_id"])
        locked_members = lock_waitlist_members(uow, peek["session_id"], {peek["member_id"]})
        if peek["member_id"] not in locked_members:
            raise DomainError("NOT_FOUND")
        s = repo.get_session_for_enroll(uow.session, peek["session_id"], for_update=True)
        e = repo.get_enrollment(uow.session, enrollment_id, for_update=True)
        if s is None or e is None:
            raise DomainError("NOT_FOUND")
        if e["status"] not in ("enrolled", "waitlisted", "pending_payment"):
            raise DomainError("ENROLLMENT_NOT_CANCELLABLE", {"enrollment_status": e["status"]})
        if s["start_at"] <= uow.now:  # 剛好開始也算已開始
            raise DomainError("SESSION_STARTED")
        repo.cancel_enrollment(uow.session, enrollment_id)
        refund_amount = 0
        if e["status"] == "enrolled" and (e["amount_payable"] or 0) > 0:
            refund_amount = session_refund(
                e["amount_payable"], s["start_at"], uow.now, int(uow.rules.get("session_cancel_refund_hours_before"))
            )
            if refund_amount > 0:
                payments.refund(uow, principal, "enrollment", enrollment_id, refund_amount)
        if e["status"] in ("enrolled", "pending_payment"):
            promote_waitlist(uow, peek["session_id"], locked_members)
        return {"id": enrollment_id, "status": "cancelled", "refund_amount": refund_amount}


def _enrollment_counts(affected: list[dict]) -> dict:
    return {
        "enrolled_count": sum(1 for r in affected if r["status"] == "enrolled"),
        "waitlist_count": sum(1 for r in affected if r["status"] == "waitlisted"),
        "pending_count": sum(1 for r in affected if r["status"] == "pending_payment"),
    }


def list_my_enrollments(engine: Engine, clock: Clock, principal: Principal) -> list[dict]:
    """會員本人的報名紀錄（Story 8.9）。唯讀、不上鎖；候補順位為派生值，待繳費附期限與 server_now，
    已報名附現在取消可退金額（與取消報名同一規則），可否取消由後端判定。"""
    with open_uow(engine, clock) as uow:
        rows = repo.list_member_enrollments(uow.session, principal.id)
        hours = int(uow.rules.get("session_cancel_refund_hours_before"))
        positions = repo.my_waitlist_positions(uow.session, principal.id, sorted({r["session_id"] for r in rows}))
        out = []
        for r in rows:
            st, pending = r["status"], r["status"] == "pending_payment"
            refundable = None
            if st == "enrolled":
                refundable = session_refund(r["amount_payable"] or 0, r["start_at"], uow.now, hours)
            out.append({
                "id": r["id"], "status": st, "amount_payable": r["amount_payable"],
                "session": {
                    "id": r["session_id"], "course_name": r["course_name"], "classroom_name": r["classroom_name"],
                    "coach_name": r["coach_name"], "session_date": r["session_date"], "start_at": r["start_at"],
                    "end_at": r["end_at"], "status": r["session_status"],
                },
                "waitlist_position": positions.get(r["session_id"]) if st == "waitlisted" else None,
                "payment_deadline": r["payment_deadline"] if pending else None,
                "server_now": uow.now if pending else None,
                "refundable_amount": refundable,
                "cancellable": st in ("enrolled", "waitlisted", "pending_payment") and r["start_at"] > uow.now,
            })
        return out


def cancel_session(engine: Engine, clock: Clock, principal: Principal, session_id: int) -> dict:
    """停課：場次 open → cancelled，同交易取消有效報名、`enrolled` 者全額退款、通知每位會員。

    鎖順序 member → course → session → enrollment（與報名、付款一致），一次影響多位會員照 6.4：
    ① 不上鎖讀出有效報名 → ② 依 member_id 升冪鎖會員 → ③ 鎖課程與場次 → ④ 鎖住後重讀 →
    ⑤ 出現第 ② 步沒鎖到的會員回 409 `SESSION_ENROLLMENT_CHANGED`（不在持有場次鎖時再鎖會員）→ ⑥ 逐筆取消、退款、通知。
    已開始的場次不可停課（避免對已上完的課退款）。任一步失敗整筆回滾。
    """
    with open_uow(engine, clock) as uow:
        found = repo.get_session(uow.session, session_id)
        if found is None:
            raise DomainError("NOT_FOUND")
        locked_members: set[int] = set()
        for member_id in sorted({r["member_id"] for r in repo.list_active_enrollments(uow.session, session_id)}):  # ①②
            identity.lock_member(uow, member_id)
            locked_members.add(member_id)
        repo.get_course(uow.session, found["course_id"], for_update=True)  # ③
        current = repo.get_session(uow.session, session_id, for_update=True)
        if current["status"] == "cancelled":
            raise DomainError("SESSION_ALREADY_CANCELLED")
        if current["start_at"] <= uow.now:
            raise DomainError("SESSION_STARTED")
        affected = repo.list_active_enrollments(uow.session, session_id, for_update=True)  # ④
        if {r["member_id"] for r in affected} - locked_members:  # ⑤
            raise DomainError("SESSION_ENROLLMENT_CHANGED", _enrollment_counts(affected))
        repo.cancel_session(uow.session, session_id)
        for r in affected:  # ⑥
            repo.cancel_enrollment(uow.session, r["id"])
            if r["status"] == "enrolled" and (r["amount_payable"] or 0) > 0:
                payments.refund(uow, principal, "enrollment", r["id"], r["amount_payable"])
            uow.notifier.notify(
                uow, r["member_id"], "session_cancelled",
                {"course_name": current["course_name"], "session_start": current["start_at"]},
            )
        return repo.get_session(uow.session, session_id)


def list_coach_sessions(engine: Engine, clock: Clock, principal: Principal) -> list[dict]:
    """教練本人的課表（Story 8.7）：只回 `coach_id＝本人` 的未停課、今天（台北）起的場次。"""
    with open_uow(engine, clock) as uow:
        return repo.list_coach_sessions(uow.session, principal.id, taipei_date(uow.now))


def get_roster(engine: Engine, clock: Clock, principal: Principal, session_id: int) -> dict:
    """場次報名名單（Story 8.7）：非本人授課或不存在一律 404；只回會員編號、姓名與出缺席，不含其他個資。"""
    with open_uow(engine, clock) as uow:
        s = repo.get_session_for_enroll(uow.session, session_id)
        info = repo.get_session(uow.session, session_id)
        if s is None or info is None:
            raise DomainError("NOT_FOUND")
        ensure_own_session(principal, info["coach_id"])
        rows = repo.list_roster(uow.session, session_id)
        briefs = identity.list_member_briefs(uow, [r["member_id"] for r in rows])
        members = sorted(
            ({"enrollment_id": r["enrollment_id"], "member_no": briefs[r["member_id"]]["member_no"],
              "name": briefs[r["member_id"]]["name"], "status": r["status"]} for r in rows),
            key=lambda m: m["member_no"],
        )
        return {
            "session_id": session_id, "course_name": info["course_name"], "classroom_name": info["classroom_name"],
            "start_at": info["start_at"], "end_at": info["end_at"], "status": info["status"],
            "enrolled_count": len(members), "seat_limit": s["seat_limit"],
            "waitlist_count": repo.count_waitlisted(uow.session, session_id), "members": members,
            "roll_call_open": info["status"] == "open" and _roll_call_window(info["start_at"], uow.now) is None,
        }


def roll_call(engine: Engine, clock: Clock, principal: Principal, session_id: int, marks: list[dict]) -> dict:
    """教練點名（Story 8.8）。路由已擋無 `take_attendance` 者；非本人授課或不存在 404（先於其他檢查）。

    鎖順序 member → course_session → enrollment：先不上鎖讀出被標報名、依 member_id 升冪鎖會員，再鎖場次並重讀、鎖報名。
    窗口（開始前 30 分鐘～開始日台北 23:59:59）與場次狀態在鎖後判定。每筆報名須屬本場次（否則 404）且為
    `enrolled`／`attended`／`absent`（否則 `ENROLLMENT_NOT_ROLLCALLABLE`），任一不符整筆回滾。
    改標 `absent` 同交易 `record_violation`；`absent` 改 `attended` 呼叫 `revoke_by_source`（原因「點名更正」、操作者為本教練）；
    與現況相同者不動。回傳本次撤銷違規的報名 id。
    """
    ids = [m["enrollment_id"] for m in marks]
    with open_uow(engine, clock) as uow:
        found = repo.get_session(uow.session, session_id)
        if found is None:
            raise DomainError("NOT_FOUND")
        ensure_own_session(principal, found["coach_id"])
        peek = repo.list_enrollments_by_ids(uow.session, ids)
        if len(peek) != len(ids) or any(r["session_id"] != session_id for r in peek):
            raise DomainError("NOT_FOUND")
        for member_id in sorted({r["member_id"] for r in peek}):
            identity.lock_member(uow, member_id)
        s = repo.get_session_for_enroll(uow.session, session_id, for_update=True)
        if s is None or s["status"] != "open":
            raise DomainError("SESSION_NOT_OPEN")
        closed = _roll_call_window(s["start_at"], uow.now)
        if closed is not None:
            raise DomainError(closed)
        rows = {r["id"]: r for r in repo.list_enrollments_by_ids(uow.session, ids, for_update=True)}
        revoked: list[int] = []
        for m in marks:
            r = rows[m["enrollment_id"]]
            if r["status"] not in ("enrolled", "attended", "absent"):
                raise DomainError("ENROLLMENT_NOT_ROLLCALLABLE", {"enrollment_status": r["status"]})
            if r["status"] == m["result"]:
                continue
            repo.set_enrollment_status(uow.session, r["id"], m["result"])
            if m["result"] == "absent":
                compliance.record_violation(
                    uow, r["member_id"], "enrollment", r["id"], "absent", uow.now,
                    source_name=s["course_name"], occurred_at=s["start_at"],
                )
            elif r["status"] == "absent":
                if compliance.revoke_by_source(uow, "enrollment", r["id"], principal.id, "點名更正") is not None:
                    revoked.append(r["id"])
        return {"session_id": session_id, "revoked_enrollment_ids": revoked}
