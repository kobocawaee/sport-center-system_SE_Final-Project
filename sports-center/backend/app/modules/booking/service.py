"""價格規則與身分別折扣維護的入口 Service（Story 4.3）。"""
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from sqlalchemy import Engine

from app.domain.pricing import Slot, reservation_amount
from app.modules.booking import repository as repo
from app.modules.booking.payable import cancel_refund
from app.domain.reservation_rules import (
    check_cancellable, check_checkin_window, check_daily_cap, check_slot_format, check_slot_timing, checkin_window, is_cancellable, payment_deadline, to_taipei,
)
from app.modules.booking.schemas import CategoryDiscountSet, PriceRuleCreate, ReservationCreate
from app.modules.compliance import public as compliance
from app.modules.identity import public as identity
from app.modules.payments import service as payments
from app.modules.venues import public as venues
from app.platform.clock import Clock, taipei_date
from app.platform.errors import DomainError
from app.platform.auth import Principal
from app.platform.ownership import ensure_self
from app.platform.permissions import allows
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
    """某場地某使用日的 24 個整點格（Story 4.4）。優先序 booked > closed（開放時間外）> ended（已開始／已過去）> available。"""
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
            elif start < open_at or end > close_at:
                status = "closed"  # 開放時間以外（過去也一樣）
            elif start <= uow.now:
                status = "ended"  # 開放時間內、已開始或已過去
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
        # 先鎖場地則後到者在此等候，之後由約束正常回 RESERVATION_OVERLAP。
        # 鎖順序固定 member → venue → reservation（R10 統計前先鎖會員列，同會員的並行建立排隊）。
        if not identity.lock_member(uow, member_id):
            raise DomainError("NOT_FOUND")
        venue = venues.get_venue(uow, data.venue_id, for_update=True)
        if venue is None:
            raise DomainError("NOT_FOUND")

        # ① 場地開放
        if venue["usage_mode"] != "reservation":
            raise DomainError("VENUE_NOT_RESERVABLE")
        if venue["status"] != "open":
            raise DomainError("VENUE_CLOSED", {"reason": venue["status"]})

        # ② 整點、營業時間內且同日（純函式固定順序）
        start = to_taipei(data.start_at)
        today = taipei_date(now)
        end, use_date = check_slot_format(start, data.hours, venue["open_time"], venue["close_time"])
        # ③ 會員不在停權期間（R7）：已鎖 member 列，在鎖內讀
        compliance.assert_not_suspended(uow, member_id, today)
        # ④ R9 預約窗口；⑤ 時段尚未開始
        check_slot_timing(start, use_date, today, int(uow.rules.get("reservation_window_days")), now)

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

        # ⑦ R10 每日上限：同會員、同使用日、同場地類型（經 venues 正規化）；已鎖 member 列，統計不會被並行寫入穿插
        booked = repo.sum_booked_hours(
            uow.session, member_id, venues.list_venue_ids_of_same_type(uow, venue["id"]), use_date, now
        )
        check_daily_cap(use_date, venue["venue_type"], booked, data.hours, int(uow.rules.get("reservation_daily_cap_hours")))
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


def list_checkin_candidates(engine: Engine, clock: Clock, member_no: str) -> dict:
    """會員當日（台北）已確認預約，附可點交時間窗與是否在窗內（Story 4.9）。"""
    with open_uow(engine, clock) as uow:
        member = identity.find_member_by_no_or_qr(uow, member_no)
        if member is None:
            raise DomainError("NOT_FOUND")
        minutes = int(uow.rules.get("checkin_window_minutes"))
        rows = repo.list_confirmed_on(uow.session, member["id"], taipei_date(uow.now))
        if not rows:
            raise DomainError("NO_CHECKIN_CANDIDATE")
        candidates = []
        for r in rows:
            ws, we = checkin_window(r["start_at"], minutes)
            candidates.append(
                {
                    "id": r["id"],
                    "venue": {"id": r["venue_id"], "name": r["venue_name"]},
                    "use_date": r["use_date"],
                    "start_at": r["start_at"],
                    "end_at": r["end_at"],
                    "window_start": ws,
                    "window_end": we,
                    "in_window": ws <= uow.now <= we,
                }
            )
        return {
            "member": {"id": member["id"], "member_no": member["member_no"], "name": member["name"]},
            "server_now": uow.now,
            "candidates": candidates,
        }


def check_in(engine: Engine, clock: Clock, reservation_id: int) -> dict:
    """點交：已確認且在時間窗內才改為使用中。鎖順序 member → venue → reservation。"""
    with open_uow(engine, clock) as uow:
        peek = repo.get_reservation(uow.session, reservation_id)
        if peek is None:
            raise DomainError("NOT_FOUND")
        identity.lock_member(uow, peek["member_id"])
        venues.get_venue(uow, peek["venue_id"], for_update=True)
        r = repo.get_reservation(uow.session, reservation_id, for_update=True)
        if r is None:
            raise DomainError("NOT_FOUND")
        if r["status"] != "confirmed":
            raise DomainError("RESERVATION_NOT_CONFIRMED", {"reservation_status": r["status"]})
        check_checkin_window(r["start_at"], uow.now, int(uow.rules.get("checkin_window_minutes")))
        if not repo.mark_in_use(uow.session, r["id"]):  # 已鎖列，正常不會發生
            raise DomainError("RESERVATION_NOT_CONFIRMED", {"reservation_status": r["status"]})
        return {
            "id": r["id"],
            "status": "in_use",
            "venue": {"id": r["venue_id"], "name": r["venue_name"]},
            "start_at": r["start_at"],
            "end_at": r["end_at"],
        }


def list_my_reservations(engine: Engine, clock: Clock, member_id: int, status: str | None) -> list[dict]:
    """會員本人的場地預約（Story 4.10）。期限、server_now 只給待繳費；點交時間窗只給已確認。"""
    with open_uow(engine, clock) as uow:
        minutes = int(uow.rules.get("checkin_window_minutes"))
        out = []
        for r in repo.list_member_reservations(uow.session, member_id, status):
            pending = r["status"] == "pending_payment"
            out.append(
                {
                    "id": r["id"],
                    "status": r["status"],
                    "venue": {"id": r["venue_id"], "name": r["venue_name"]},
                    "use_date": r["use_date"],
                    "start_at": r["start_at"],
                    "end_at": r["end_at"],
                    "amount_payable": r["amount_payable"],
                    "cancel_reason": r["cancel_reason"],
                    "payment_deadline": r["payment_deadline"] if pending else None,
                    "server_now": uow.now if pending else None,
                    "checkin_window_minutes": minutes if r["status"] == "confirmed" else None,
                    "cancellable": is_cancellable(r["status"], r["start_at"], uow.now, r["payment_deadline"]),
                }
            )
        return out


def cancel_reservation(engine: Engine, clock: Clock, principal: Principal, reservation_id: int) -> dict:
    """取消場地預約（Story 6.2）。路由已擋掉既無 reserve 也無 cancel_reservation_for_member 者。

    會員只能取消自己的（他人 404，且不鎖）；具 cancel_reservation_for_member 者可代取消。
    鎖順序 member → venue → reservation（同 `payable._lock_and_load`，不可先鎖 venue）；鎖完才判定、改狀態、呼叫 `payments.refund`
    （refund 內的 lock_for_refund 在同一交易重鎖同樣的列，無妨）。
    重送防護（W2）：取消與退款同一交易，第二次送出時狀態已是 cancelled → RESERVATION_NOT_CANCELLABLE，不另用 Idempotency-Key。
    """
    by_staff = allows(principal, "cancel_reservation_for_member")
    if not by_staff and not allows(principal, "reserve"):
        raise DomainError("FORBIDDEN")
    with open_uow(engine, clock) as uow:
        peek = repo.get_reservation(uow.session, reservation_id)
        if peek is None:
            raise DomainError("NOT_FOUND")
        if not by_staff:
            ensure_self(principal, peek["member_id"])  # 他人的預約 404，先於任何鎖
        if not identity.lock_member(uow, peek["member_id"]):
            raise DomainError("NOT_FOUND")
        if venues.get_venue(uow, peek["venue_id"], for_update=True) is None:
            raise DomainError("NOT_FOUND")
        r = repo.get_reservation(uow.session, reservation_id, for_update=True)
        if r is None:
            raise DomainError("NOT_FOUND")
        check_cancellable(r["status"], r["start_at"], uow.now, r["payment_deadline"])
        _, refundable, _, _ = cancel_refund(uow, r)
        reason = "staff_cancelled" if by_staff else "member_cancelled"
        if not repo.cancel_by_request(uow.session, r["id"], reason):  # 已鎖列，正常不會發生
            raise DomainError("RESERVATION_NOT_CANCELLABLE", {"reservation_status": r["status"]})
        refund_amount = 0
        if r["status"] == "confirmed" and refundable > 0:
            payments.refund(uow, principal, "reservation", r["id"], refundable)
            refund_amount = refundable
        return {"id": r["id"], "status": "cancelled", "cancel_reason": reason, "refund_amount": refund_amount}


def list_counter_reservations(engine: Engine, clock: Clock, member_no: str) -> list[dict]:
    """櫃台代取消用：會員未來與進行中的預約，每筆附 cancellable（路由已檢查 cancel_reservation_for_member）。"""
    with open_uow(engine, clock) as uow:
        member = identity.find_member_by_no_or_qr(uow, member_no)
        if member is None:
            raise DomainError("NOT_FOUND")
        return [
            {
                "id": r["id"],
                "status": r["status"],
                "venue": {"id": r["venue_id"], "name": r["venue_name"]},
                "use_date": r["use_date"],
                "start_at": r["start_at"],
                "end_at": r["end_at"],
                "amount_payable": r["amount_payable"],
                "cancellable": is_cancellable(r["status"], r["start_at"], uow.now, r["payment_deadline"]),
            }
            for r in repo.list_counter_reservations(uow.session, member["id"], uow.now)
        ]
