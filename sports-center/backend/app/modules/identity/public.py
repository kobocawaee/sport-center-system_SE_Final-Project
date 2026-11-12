"""identity 對其他模組公開的函式。第一參數收 `uow`，不開交易、不 commit。"""
from app.modules.identity import repository
from app.platform.uow import UnitOfWork


def find_member_by_no_or_qr(uow: UnitOfWork, member_no: str) -> dict | None:
    """以會員編號或 QR 內容（Story 2.3：QR 內容即 `member_no`）找會員。

    去頭尾空白、轉大寫後完全比對；查無回 None。供 Epic 4（刷卡入場）、Epic 5（櫃台售票）使用。
    """
    key = member_no.strip().upper()
    if "\x00" in key:  # 掃到的 QR 內容可能含 NUL；PostgreSQL 文字欄位不能含 NUL，直接視為查無
        return None
    return repository.get_member_by_no(uow.session, key)
