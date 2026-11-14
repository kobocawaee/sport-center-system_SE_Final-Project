"""booking 對其他模組公開的函式。第一參數收 `uow`，不開交易、不 commit。"""
from app.modules.booking import repository
from app.platform.uow import UnitOfWork


def list_future_reservations(uow: UnitOfWork, venue_id: int) -> list[dict]:
    """場地尚未開始、仍有效（已確認，或未逾期的待繳費）的預約，供場地改為維修中／停用前檢查（Story 4.5）。"""
    return repository.list_future_reservations(uow.session, venue_id, uow.now)
