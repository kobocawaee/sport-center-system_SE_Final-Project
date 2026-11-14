"""venues 對其他模組公開的函式。第一參數收 `uow`，不開交易、不 commit。"""
from app.modules.venues import repository
from app.platform.uow import UnitOfWork


def get_venue(uow: UnitOfWork, venue_id: int) -> dict | None:
    """依 id 取場地（不論狀態）；查無回 None。"""
    return repository.get_venue(uow.session, venue_id)
