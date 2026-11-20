"""access 對其他模組公開的函式。第一參數收 `uow`，不開交易、不 commit。"""
from app.modules.access import service
from app.platform.uow import UnitOfWork


def list_open_entry_occupancy(uow: UnitOfWork) -> list[dict]:
    """開放中入場制場地的即時在場人數 `{venue_id, name, current, capacity}`（與 Story 5.9 同一份數字，不另算）。"""
    return service.occupancy_items(uow)
