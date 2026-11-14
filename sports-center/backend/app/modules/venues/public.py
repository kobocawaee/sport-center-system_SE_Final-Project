"""venues 對其他模組公開的函式。第一參數收 `uow`，不開交易、不 commit。"""
from app.modules.venues import repository
from app.platform.uow import UnitOfWork


def get_venue(uow: UnitOfWork, venue_id: int) -> dict | None:
    """依 id 取場地（不論狀態）；查無回 None。"""
    return repository.get_venue(uow.session, venue_id)


def list_venue_ids_of_same_type(uow: UnitOfWork, venue_id: int) -> list[int]:
    """與該場地同類型（類型比對不分大小寫，不論場地狀態）的場地 id，含自己；供 R10 每日上限依類型合計。"""
    return repository.list_venue_ids_by_type_of(uow.session, venue_id)
