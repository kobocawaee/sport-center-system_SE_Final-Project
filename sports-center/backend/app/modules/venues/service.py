"""場地維護的入口 Service（Story 4.1）。"""
from sqlalchemy import Engine

from app.modules.venues import repository as repo
from app.modules.venues.schemas import VenueCreate, VenueUpdate, normalize_venue_type
from app.platform.clock import Clock
from app.platform.errors import DomainError
from app.platform.uow import open_uow


def list_venues(
    engine: Engine, clock: Clock, *, include_inactive: bool, usage_mode: str | None, venue_type: str | None
) -> list[dict]:
    vt = normalize_venue_type(venue_type) if venue_type is not None else None
    with open_uow(engine, clock) as uow:
        return repo.list_venues(uow.session, include_inactive=include_inactive, usage_mode=usage_mode, venue_type=vt)


def create_venue(engine: Engine, clock: Clock, data: VenueCreate) -> dict:
    with open_uow(engine, clock) as uow:
        return repo.insert_venue(uow.session, data.model_dump(), uow.now)


def update_venue(engine: Engine, clock: Clock, venue_id: int, data: VenueUpdate) -> dict:
    """先鎖定該列再以「合併後的值」檢查開閉館先後；DB 的 CHECK 是最後防線。"""
    changes = {f: getattr(data, f) for f in data.model_fields_set}
    with open_uow(engine, clock) as uow:
        current = repo.get_venue(uow.session, venue_id, for_update=True)
        if current is None:
            raise DomainError("NOT_FOUND")
        after = {**current, **changes}
        if after["open_time"] >= after["close_time"]:
            field = "close_time" if "close_time" in changes else "open_time"
            raise DomainError("VALIDATION_ERROR", {"fields": [{"field": field, "reason": "開始時間須早於結束時間"}]})
        return repo.update_venue(uow.session, venue_id, changes)
