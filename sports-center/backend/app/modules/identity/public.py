"""identity 對其他模組公開的函式。第一參數收 `uow`，不開交易、不 commit。"""
from datetime import date
from decimal import Decimal

from app.modules.identity import repository, staff_repository
from app.platform.uow import UnitOfWork


def find_member_by_no_or_qr(uow: UnitOfWork, member_no: str) -> dict | None:
    """以會員編號或 QR 內容（Story 2.3：QR 內容即 `member_no`）找會員。

    去頭尾空白、轉大寫後完全比對；查無回 None。供 Epic 4（刷卡入場）、Epic 5（櫃台售票）使用。
    """
    key = member_no.strip().upper()
    if "\x00" in key:  # 掃到的 QR 內容可能含 NUL；PostgreSQL 文字欄位不能含 NUL，直接視為查無
        return None
    return repository.get_member_by_no(uow.session, key)


def get_discount_rate(uow: UnitOfWork, category: str, on_date: date) -> Decimal:
    """身分別折扣比例（`Decimal`，例如 `Decimal("0.50")`）：取 `on_date` 已生效且生效日最晚的一筆。

    各身分別為等價類別、折扣不疊加（R11）。供 Epic 3、4 計價使用。未知身分別或當日尚無生效資料拋 `ValueError`。
    """
    rate = repository.get_discount_rate(uow.session, category, on_date)
    if rate is None:
        raise ValueError(f"查無 {category} 在 {on_date} 的折扣")
    return rate


def list_category_discounts(uow: UnitOfWork) -> list[dict]:
    """全部身分別折扣紀錄（含已被取代與尚未生效者），依身分別、生效日新到舊。"""
    return repository.list_category_discounts(uow.session)


def set_category_discount(uow: UnitOfWork, category: str, rate: Decimal, effective_date: date) -> dict:
    """設定身分別折扣（Story 4.3）：同身分別、同生效日已有紀錄則覆寫 rate，否則新增。
    範圍（0＜rate≤1）與生效日不得早於今天由呼叫端（入口 Service）檢查；資料庫 CHECK 為最後防線。"""
    return repository.upsert_category_discount(uow.session, category, rate, effective_date)


def get_member_category(uow: UnitOfWork, member_id: int) -> str | None:
    """會員目前的身分別（`general`／`senior`／`disabled`／`local_resident`）；查無會員回 None。"""
    member = repository.get_member(uow.session, member_id)
    return member["category"] if member else None


def list_member_briefs(uow: UnitOfWork, member_ids: list[int]) -> dict[int, dict]:
    """會員簡表 `{id: {id, name, member_no}}`（Story 6.4 受影響清單用）；查無的 id 不在結果中。"""
    out = {}
    for mid in member_ids:
        m = repository.get_member(uow.session, mid)
        if m:
            out[mid] = {"id": m["id"], "name": m["name"], "member_no": m["member_no"]}
    return out


def lock_member(uow: UnitOfWork, member_id: int) -> bool:
    """鎖定會員列直到交易結束，讓同一會員的並行建立預約排隊（R10 統計前先鎖，鎖順序 member → venue → reservation）；查無回 False。"""
    return repository.lock_member(uow.session, member_id)


def get_staff_brief(uow: UnitOfWork, staff_id: int) -> dict | None:
    """員工簡表 `{id, name, role, status}`（Story 8.1 檢查教練用）；查無回 None。不鎖列。"""
    staff = staff_repository.get_staff(uow.session, staff_id)
    if staff is None:
        return None
    return {"id": staff["id"], "name": staff["name"], "role": staff["role"], "status": staff["status"]}


def lock_staff(uow: UnitOfWork, staff_id: int) -> bool:
    """鎖定員工列（單表 FOR UPDATE，直到交易結束）；查無回 False。供課程排程（教練時段 EXCLUDE）讓同教練的請求排隊；
    一次鎖多位時須依 id 由小到大（課程鎖順序 course → staff → venue）。"""
    return staff_repository.get_staff(uow.session, staff_id, for_update=True) is not None


def list_active_coaches(uow: UnitOfWork) -> list[dict]:
    """啟用中教練 `[{id, name}]`，依 id 排序（Story 8.1）。"""
    return staff_repository.list_active_coaches(uow.session)
