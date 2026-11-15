"""venues 對其他模組公開的函式。第一參數收 `uow`，不開交易、不 commit。"""
from app.modules.venues import repository
from app.platform.uow import UnitOfWork


def get_venue(uow: UnitOfWork, venue_id: int, *, for_update: bool = False) -> dict | None:
    """依 id 取場地（不論狀態）；查無回 None。`for_update=True` 鎖定該列（直到交易結束），
    供建立預約時讓同場地的寫入排隊，避免並行插入互相等待 EXCLUDE 約束而死結。"""
    return repository.get_venue(uow.session, venue_id, for_update=for_update)


def list_venue_ids_of_same_type(uow: UnitOfWork, venue_id: int) -> list[int]:
    """與該場地同類型（類型比對不分大小寫，不論場地狀態）的場地 id，含自己；供 R10 每日上限依類型合計。"""
    return repository.list_venue_ids_by_type_of(uow.session, venue_id)


def list_open_entry_venues(uow: UnitOfWork) -> list[dict]:
    """開放中的入場制場地，依 id 遞增；供公開的在場人數查詢（Story 5.9）。"""
    return repository.list_venues(uow.session, include_inactive=False, usage_mode="entry", venue_type=None)
