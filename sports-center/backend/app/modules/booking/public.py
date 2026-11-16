"""booking 對其他模組公開的函式。第一參數收 `uow`，不開交易、不 commit。"""
from app.modules.booking import repository
from app.platform.errors import DomainError
from app.platform.uow import UnitOfWork


def list_future_reservations(uow: UnitOfWork, venue_id: int) -> list[dict]:
    """場地尚未開始、仍有效（已確認，或未逾期的待繳費）的預約，供場地改為維修中／停用前檢查（Story 4.5）。"""
    return repository.list_future_reservations(uow.session, venue_id, uow.now)


def list_affected_reservations(uow: UnitOfWork, venue_id: int, *, for_update: bool = False) -> list[dict]:
    """場地停用／維修時會被取消的預約（Story 6.4），依 member_id、開始時間、id 排序。
    `for_update=True` 鎖住這些預約列；呼叫端須已依 member → venue 順序上鎖。"""
    return repository.list_affected_reservations(uow.session, venue_id, uow.now, for_update=for_update)


def cancel_for_venue_closed(uow: UnitOfWork, reservation_id: int) -> None:
    """因場地停用取消預約（`cancel_reason=venue_closed`）。呼叫端須已鎖住該預約；不退款、不通知。"""
    if not repository.cancel_by_request(uow.session, reservation_id, "venue_closed"):
        raise DomainError("RESERVATION_NOT_CANCELLABLE")
