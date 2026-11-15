"""票種維護的入口 Service（Story 5.1）。"""
from sqlalchemy import Engine

from app.domain.entry_rules import check_opening, pick_ticket, rejection_for
from app.modules.access import repository as repo
from app.modules.access.payable import CounterTarget, MemberTicketSource
from app.modules.access.schemas import TicketTypeCreate, TicketTypeUpdate, merged_problems
from app.modules.identity import public as identity
from app.modules.payments import service as payments
from app.modules.venues import public as venues
from app.platform.clock import Clock, taipei_date
from app.platform.errors import DomainError
from app.platform.uow import UnitOfWork, open_uow


def _check_venue(uow: UnitOfWork, venue_id: int) -> None:
    venue = venues.get_venue(uow, venue_id)
    if venue is None:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "venue_id", "reason": "場地不存在"}]})
    if venue["usage_mode"] != "entry":
        raise DomainError("TICKET_VENUE_NOT_ENTRY")


def list_ticket_types(engine: Engine, clock: Clock, *, status: str | None) -> list[dict]:
    with open_uow(engine, clock) as uow:
        return repo.list_ticket_types(uow.session, status=status)


def create_ticket_type(engine: Engine, clock: Clock, data: TicketTypeCreate) -> dict:
    values = data.model_dump()
    problems = merged_problems(values["kind"], values["uses"])
    if problems:
        raise DomainError("VALIDATION_ERROR", {"fields": problems})
    with open_uow(engine, clock) as uow:
        _check_venue(uow, values["venue_id"])
        new_id = repo.insert_ticket_type(uow.session, values, uow.now)
        return repo.get_ticket_type(uow.session, new_id)


def update_ticket_type(engine: Engine, clock: Clock, ticket_type_id: int, data: TicketTypeUpdate) -> dict:
    """先鎖該列，再以「合併後的值」檢查次數與類型的關係；DB 的 CHECK 是最後防線。"""
    changes = {f: getattr(data, f) for f in data.model_fields_set}
    with open_uow(engine, clock) as uow:
        current = repo.get_ticket_type(uow.session, ticket_type_id, for_update=True)
        if current is None:
            raise DomainError("NOT_FOUND")
        after = {**current, **changes}
        problems = merged_problems(after["kind"], after["uses"])
        if problems:
            raise DomainError("VALIDATION_ERROR", {"fields": problems})
        if "venue_id" in changes:
            _check_venue(uow, changes["venue_id"])
        repo.update_ticket_type(uow.session, ticket_type_id, changes)
        return repo.get_ticket_type(uow.session, ticket_type_id)


# ---- 櫃台售票（Story 5.4）：路由已檢查 sell_ticket ----


def _find_member(uow: UnitOfWork, member_no: str) -> dict:
    member = identity.find_member_by_no_or_qr(uow, member_no)
    if member is None:
        raise DomainError("NOT_FOUND")
    return member


def quote_counter_ticket(engine: Engine, clock: Clock, staff, member_no: str, ticket_type_id: int) -> dict:
    """唯讀報價：金額經 MemberTicketSource.prepare（與線上購買、售票同一套），不寫入。"""
    with open_uow(engine, clock) as uow:
        member = _find_member(uow, member_no)
        prepared = MemberTicketSource().prepare(uow, staff, CounterTarget(member["id"], ticket_type_id))
        return {
            "member_no": member["member_no"],
            "member_name": member["name"],
            "member_category": member["category"],
            "ticket_type_id": ticket_type_id,
            "item_name": prepared.item_name,
            "amount": prepared.amount,
        }


def sell_counter_ticket(engine: Engine, clock: Clock, staff, member_no: str, ticket_type_id: int, key: str) -> dict:
    with open_uow(engine, clock) as uow:
        member = _find_member(uow, member_no)
    result = payments.pay_counter(
        engine, clock, staff, "member_ticket", CounterTarget(member["id"], ticket_type_id), member["id"], key
    )
    return {
        "payment_id": result.payment_id,
        "member_no": member["member_no"],
        "member_name": member["name"],
        "item_name": result.item_name,
        "amount": result.amount,
    }


# ---- 刷卡入場（Story 5.5）：路由已檢查 entry_scan ----


def occupancy(uow: UnitOfWork, venue_id: int) -> int:
    """場地目前在場人數（AD-8：未離場的 `entry` 筆數，每次現算，不存欄位、不快取）。
    要得到不被並行改變的數字，呼叫端須已鎖 `venue` 列（入場時如此）。"""
    return repo.count_open_entries(uow.session, venue_id)


def _check_capacity(uow: UnitOfWork, venue: dict) -> None:
    """容量取自 `venue.capacity`（不寫死）；在場人數已達容量就拒絕。
    順序固定在「不在場內」之後、選票之前；呼叫前已鎖 venue 列，故人數不會在檢查與寫入之間被並行改變。"""
    current = occupancy(uow, venue["id"])
    if current >= venue["capacity"]:
        raise DomainError("VENUE_FULL", {"current": current, "capacity": venue["capacity"]})


def entry_scan(engine: Engine, clock: Clock, member_no: str, venue_id: int) -> dict:
    """鎖順序 member → venue → member_ticket；任何拒絕整筆回滾（無 entry、無扣次）。"""
    with open_uow(engine, clock) as uow:
        member = _find_member(uow, member_no)
        if not identity.lock_member(uow, member["id"]):
            raise DomainError("NOT_FOUND")
        venue = venues.get_venue(uow, venue_id, for_update=True)  # 鎖 venue 列，讓同場地的入場排隊後再算人數
        if venue is None or venue["usage_mode"] != "entry":
            raise DomainError("NOT_FOUND")
        check_opening(venue["status"], uow.now, venue["open_time"], venue["close_time"])
        if repo.has_open_entry(uow.session, member["id"], venue["id"]):
            raise DomainError("ALREADY_INSIDE")
        _check_capacity(uow, venue)

        # 先鎖票，再用另一個 statement 讀有效狀態（讀到鎖之後的值）
        repo.lock_member_tickets(uow.session, member["id"], venue["id"])
        tickets = repo.list_effective_tickets(uow.session, member["id"], venue["id"], taipei_date(uow.now))
        ticket = pick_ticket(tickets)
        if ticket is None:
            raise rejection_for(tickets)
        remaining = ticket["remaining_uses"]
        if ticket["kind"] != "monthly":
            remaining = repo.deduct_use(uow.session, ticket["id"])
        entry_id = repo.insert_entry(
            uow.session, member_id=member["id"], member_ticket_id=ticket["id"], venue_id=venue["id"], entry_at=uow.now
        )
        if entry_id is None:
            raise DomainError("ALREADY_INSIDE")
        return {
            "entry_id": entry_id,
            "member_no": member["member_no"],
            "member_name": member["name"],
            "venue_id": venue["id"],
            "venue_name": venue["name"],
            "entry_at": uow.now,
            "occupancy": occupancy(uow, venue["id"]),  # 入場後的人數（已含本筆）
            "capacity": venue["capacity"],
            "ticket": {"id": ticket["id"], "kind": ticket["kind"], "remaining_uses": remaining, "end_date": ticket["end_date"]},
        }
