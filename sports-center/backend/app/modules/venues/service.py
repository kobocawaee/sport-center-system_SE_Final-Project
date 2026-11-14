"""場地維護的入口 Service（Story 4.1）。"""
from zoneinfo import ZoneInfo

from sqlalchemy import Engine

from app.modules.booking import public as booking
from app.modules.venues import repository as repo
from app.modules.venues.schemas import VenueCreate, VenueUpdate, normalize_venue_type
from app.platform.clock import Clock
from app.platform.errors import DomainError
from app.platform.uow import open_uow

_TAIPEI = ZoneInfo("Asia/Taipei")


def list_venues(
    engine: Engine, clock: Clock, *, include_inactive: bool, usage_mode: str | None, venue_type: str | None
) -> list[dict]:
    vt = (normalize_venue_type(venue_type) or None) if venue_type is not None else None  # 全空白視為未篩選
    with open_uow(engine, clock) as uow:
        return repo.list_venues(uow.session, include_inactive=include_inactive, usage_mode=usage_mode, venue_type=vt)


def create_venue(engine: Engine, clock: Clock, data: VenueCreate) -> dict:
    with open_uow(engine, clock) as uow:
        repo.lock_venue_types(uow.session)
        values = data.model_dump()
        # 類型不分大小寫：已有同名（大小寫不同）的類型時沿用既有寫法，不改動既有資料
        values["venue_type"] = repo.find_existing_type(uow.session, values["venue_type"]) or values["venue_type"]
        return repo.insert_venue(uow.session, values, uow.now)


def update_venue(engine: Engine, clock: Clock, venue_id: int, data: VenueUpdate) -> dict:
    """先鎖定該列再以「合併後的值」檢查開閉館先後；DB 的 CHECK 是最後防線。"""
    changes = {f: getattr(data, f) for f in data.model_fields_set}
    with open_uow(engine, clock) as uow:
        if "venue_type" in changes:
            repo.lock_venue_types(uow.session)
        current = repo.get_venue(uow.session, venue_id, for_update=True)
        if current is None:
            raise DomainError("NOT_FOUND")
        if "venue_type" in changes:  # 沿用其他場地既有的寫法（略過自己，單獨使用者可只改大小寫）
            changes["venue_type"] = (
                repo.find_existing_type(uow.session, changes["venue_type"], exclude_id=venue_id) or changes["venue_type"]
            )
        after = {**current, **changes}
        if after["open_time"] >= after["close_time"]:
            field = "close_time" if "close_time" in changes else "open_time"
            raise DomainError("VALIDATION_ERROR", {"fields": [{"field": field, "reason": "開始時間須早於結束時間"}]})
        if changes.get("status") in ("maintenance", "disabled"):
            future = booking.list_future_reservations(uow, venue_id)  # Story 6.4 起改為確認後自動取消並退款
            if future:
                raise DomainError(
                    "VENUE_HAS_FUTURE_RESERVATIONS",
                    {
                        "reservations": [
                            {
                                "id": r["id"],
                                "status": r["status"],
                                "start_at": r["start_at"].astimezone(_TAIPEI).isoformat(),
                                "end_at": r["end_at"].astimezone(_TAIPEI).isoformat(),
                            }
                            for r in future
                        ]
                    },
                )
        return repo.update_venue(uow.session, venue_id, changes)
