"""票種維護的入口 Service（Story 5.1）。"""
from sqlalchemy import Engine

from app.modules.access import repository as repo
from app.modules.access.schemas import TicketTypeCreate, TicketTypeUpdate, merged_problems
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
