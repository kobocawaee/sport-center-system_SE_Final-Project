"""票種維護的入口 Service（Story 5.1）。"""
from sqlalchemy import Engine

from app.modules.access import repository as repo
from app.modules.access.payable import CounterTarget, MemberTicketSource
from app.modules.access.schemas import TicketTypeCreate, TicketTypeUpdate, merged_problems
from app.modules.identity import public as identity
from app.modules.payments import service as payments
from app.modules.venues import public as venues
from app.platform.clock import Clock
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
