"""價格規則與身分別折扣維護的入口 Service（Story 4.3）。"""
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from sqlalchemy import Engine

from app.domain.pricing import Slot, reservation_amount
from app.modules.booking import repository as repo
from app.domain.reservation_rules import payment_deadline
from app.modules.booking.schemas import CategoryDiscountSet, PriceRuleCreate, ReservationCreate
from app.modules.identity import public as identity
from app.modules.venues import public as venues
from app.platform.clock import Clock, taipei_date
from app.platform.errors import DomainError
from app.platform.uow import open_uow


def with_state(rows: list[dict], group_key, today: date) -> list[dict]:
    """每組（依 group_key）今天已生效且生效日最晚者為 current，其餘已生效為 superseded，未生效為 scheduled。"""
    current: dict = {}
    for r in rows:
        if r["effective_date"] <= today:
            k = group_key(r)
            if k not in current or r["effective_date"] > current[k]["effective_date"]:
                current[k] = r
    out = []
    for r in rows:
        if r["effective_date"] > today:
            state = "scheduled"
        else:
            state = "current" if current[group_key(r)] is r else "superseded"
        out.append({**r, "state": state})
    return out


def _rule_key(r: dict) -> tuple:
    return (r["venue_id"], r["time_type"])


def _category_key(r: dict) -> str:
    return r["category"]


def list_price_rules(engine: Engine, clock: Clock, venue_id: int | None) -> list[dict]:
    with open_uow(engine, clock) as uow:
        rows = repo.list_price_rules(uow.session, venue_id)
        return with_state(rows, _rule_key, taipei_date(uow.now))


def create_price_rule(engine: Engine, clock: Clock, data: PriceRuleCreate) -> dict:
    with open_uow(engine, clock) as uow:
        if venues.get_venue(uow, data.venue_id) is None:
            raise DomainError("NOT_FOUND")
        row = repo.insert_price_rule(uow.session, data.model_dump(), uow.now)
        if row is None:
            raise DomainError("PRICE_RULE_EXISTS")
        # state 需與同組其他規則比較，故讀回該組後判定
        group = repo.list_price_rules(uow.session, row["venue_id"], row["time_type"])
        return next(r for r in with_state(group, _rule_key, taipei_date(uow.now)) if r["id"] == row["id"])


def list_category_discounts(engine: Engine, clock: Clock) -> list[dict]:
    with open_uow(engine, clock) as uow:
        return with_state(identity.list_category_discounts(uow), _category_key, taipei_date(uow.now))


def set_category_discount(engine: Engine, clock: Clock, data: CategoryDiscountSet) -> dict:
    with open_uow(engine, clock) as uow:
        today = taipei_date(uow.now)
        if data.effective_date < today:
            raise DomainError("PAST_EFFECTIVE_DATE")
        row = identity.set_category_discount(uow, data.category, data.rate, data.effective_date)
        group = [r for r in identity.list_category_discounts(uow) if r["category"] == data.category]
        return next(r for r in with_state(group, _category_key, today) if r["id"] == row["id"])


_TAIPEI = ZoneInfo("Asia/Taipei")


def list_slots(engine: Engine, clock: Clock, member_id: int, venue_id: int, use_date: date) -> dict:
    """某場地某使用日的 24 個整點格（Story 4.4）。優先序 booked > closed > available。"""
    with open_uow(engine, clock) as uow:
        venue = venues.get_venue(uow, venue_id)
        if venue is None or venue["status"] != "open" or venue["usage_mode"] != "reservation":
            raise DomainError("NOT_FOUND")
        today = taipei_date(uow.now)
        window = int(uow.rules.get("reservation_window_days"))
        if not (today <= use_date <= today + timedelta(days=window)):
            raise DomainError("OUT_OF_WINDOW", {"today": today.isoformat(), "window_days": window})
        cap = int(uow.rules.get("reservation_daily_cap_hours"))

        category = identity.get_member_category(uow, member_id)
        if category is None:
            raise DomainError("NOT_FOUND")
        discount = identity.get_discount_rate(uow, category, today)
        rules = [SimpleNamespace(**r) for r in repo.list_price_rules(uow.session, venue_id)]

        day_start = datetime.combine(use_date, time(0), tzinfo=_TAIPEI)
        open_at = datetime.combine(use_date, venue["open_time"], tzinfo=_TAIPEI)
        close_at = datetime.combine(use_date, venue["close_time"], tzinfo=_TAIPEI)
        reservations = repo.list_occupying_reservations(
            uow.session, venue_id, day_start, day_start + timedelta(days=1), uow.now
        )

        slots = []
        for h in range(24):
            start = day_start + timedelta(hours=h)
            end = start + timedelta(hours=1)
            status, amount = "available", None
            if any(r["start_at"] < end and r["end_at"] > start for r in reservations):
                status = "booked"
            elif start <= uow.now or start < open_at or end > close_at:
                status = "closed"  # 已開始／已過去、開放時間以外
            else:
                try:
                    amount = reservation_amount([Slot(venue_id, start)], rules, discount)
                except DomainError:  # NO_PRICE_RULE：該格不可預約
                    status = "closed"
            slots.append({"start_at": start, "end_at": end, "status": status, "amount": amount})

        type_ids = venues.list_venue_ids_of_same_type(uow, venue_id)
        return {
            "use_date": use_date,
            "today": today,
            "window_days": window,
            "venue": {
                "id": venue["id"],
                "name": venue["name"],
                "venue_type": venue["venue_type"],
                "open_time": venue["open_time"].strftime("%H:%M"),
                "close_time": venue["close_time"].strftime("%H:%M"),
            },
            "slots": slots,
            "booked_hours": repo.sum_booked_hours(uow.session, member_id, type_ids, use_date, uow.now),
            "cap_hours": cap,
            "server_now": uow.now,
            "payment_deadline_hours": int(uow.rules.get("payment_deadline_hours")),
        }


def create_reservation(engine: Engine, clock: Clock, member_id: int, data: ReservationCreate) -> dict:
    """建立待繳費預約（Story 4.5）。檢查清單依序，第一個失敗者決定錯誤；失敗時整個交易回滾、無新列。"""
    with open_uow(engine, clock) as uow:
        now = uow.now
        # 鎖定場地列：同場地的建立排隊執行。兩筆重疊的 INSERT 並行時，EXCLUDE 約束會讓雙方互相等待而死結（500），
        # 先鎖場地則後到者在此等候，之後由約束正常回 RESERVATION_OVERLAP。鎖順序：member → venue → reservation
        venue = venues.get_venue(uow, data.venue_id, for_update=True)
        if venue is None:
            raise DomainError("NOT_FOUND")

        # ① 場地開放
        if venue["usage_mode"] != "reservation":
            raise DomainError("VENUE_NOT_RESERVABLE")
        if venue["status"] != "open":
            raise DomainError("VENUE_CLOSED", {"reason": venue["status"]})

        # ② 整點、營業時間內且同一天
        start = data.start_at.replace(tzinfo=_TAIPEI) if data.start_at.tzinfo is None else data.start_at.astimezone(_TAIPEI)
        if start.minute or start.second or start.microsecond:
            raise DomainError("INVALID_SLOT")
        end = start + timedelta(hours=data.hours)
        use_date = start.date()
        open_at = datetime.combine(use_date, venue["open_time"], tzinfo=_TAIPEI)
        close_at = datetime.combine(use_date, venue["close_time"], tzinfo=_TAIPEI)
        if start < open_at or end > close_at:
            raise DomainError(
                "OUTSIDE_OPENING_HOURS",
                {"open_time": venue["open_time"].strftime("%H:%M"), "close_time": venue["close_time"].strftime("%H:%M")},
            )

        # ③ 會員不在停權期間（R7）：Story 7.2 的 ComplianceService.assert_not_suspended 接在這裡

        # ④ R9 窗口
        today = taipei_date(now)
        window = int(uow.rules.get("reservation_window_days"))
        if not (today <= use_date <= today + timedelta(days=window)):
            raise DomainError("OUT_OF_WINDOW", {"today": today.isoformat(), "window_days": window})

        # ⑤ 時段尚未開始
        if start <= now:
            raise DomainError("SLOT_IN_PAST")

        # ⑥ R1 不重疊：先惰性取消已逾期的待繳費，再靠 EXCLUDE 約束擋下其餘重疊（含並行）
        repo.cancel_expired_overlapping(uow.session, venue["id"], start, end, now)

        category = identity.get_member_category(uow, member_id)
        if category is None:
            raise DomainError("NOT_FOUND")
        discount = identity.get_discount_rate(uow, category, today)
        rules = [SimpleNamespace(**r) for r in repo.list_price_rules(uow.session, venue["id"])]
        amount = reservation_amount(
            [Slot(venue["id"], start + timedelta(hours=h)) for h in range(data.hours)], rules, discount
        )

        # ⑦ R10 每日上限：Story 4.6 補上
        row = repo.insert_reservation(
            uow.session,
            {
                "member_id": member_id,
                "venue_id": venue["id"],
                "use_date": use_date,
                "start_at": start,
                "end_at": end,
                "amount_payable": amount,
                "payment_deadline": payment_deadline(now, start, int(uow.rules.get("payment_deadline_hours"))),
                "created_at": now,
            },
        )
        if row is None:
            raise DomainError("RESERVATION_OVERLAP", {"venue_id": venue["id"]})
        return {**row, "venue": {"id": venue["id"], "name": venue["name"]}, "server_now": now}
