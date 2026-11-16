"""場地維護的入口 Service（Story 4.1、6.4）。"""
from zoneinfo import ZoneInfo

from sqlalchemy import Engine

from app.modules.booking import public as booking
from app.modules.identity import public as identity
from app.modules.payments import service as payments
from app.modules.venues import repository as repo
from app.modules.venues.schemas import META_FIELDS, VenueCreate, VenueUpdate, normalize_venue_type
from app.platform.auth import Principal
from app.platform.clock import Clock
from app.platform.errors import DomainError
from app.platform.uow import UnitOfWork, open_uow

_TAIPEI = ZoneInfo("Asia/Taipei")
_CLOSING = ("maintenance", "disabled")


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


def _affected_details(uow: UnitOfWork, affected: list[dict]) -> dict:
    """409 的 details：受影響預約（含會員、日期時段、狀態、可退金額）與退款總額。
    可退金額＝已確認者的 `amount_payable`（全額，不受 R6 當天不退限制）；待繳費為 0。"""
    members = identity.list_member_briefs(uow, sorted({r["member_id"] for r in affected}))
    items = []
    for r in affected:
        refundable = r["amount_payable"] if r["status"] == "confirmed" else 0
        items.append(
            {
                "id": r["id"],
                "status": r["status"],
                "use_date": r["use_date"].isoformat(),
                "start_at": r["start_at"].astimezone(_TAIPEI).isoformat(),
                "end_at": r["end_at"].astimezone(_TAIPEI).isoformat(),
                "member": members.get(r["member_id"], {"id": r["member_id"], "name": "", "member_no": ""}),
                "refundable_amount": refundable,
            }
        )
    return {"reservations": items, "refund_total": sum(i["refundable_amount"] for i in items)}


def _close_reservations(uow: UnitOfWork, principal: Principal, affected: list[dict], venue_name: str, reason: str) -> None:
    """逐筆取消、已確認者全額退款、通知；任一步丟錯即向上拋，由入口交易整筆回滾（不吞錯）。"""
    for r in affected:
        booking.cancel_for_venue_closed(uow, r["id"])
        if r["status"] == "confirmed" and r["amount_payable"] > 0:
            payments.refund(uow, principal, "reservation", r["id"], r["amount_payable"])
        uow.notifier.notify(
            uow,
            r["member_id"],
            "reservation_venue_closed",
            {"venue_name": venue_name, "reservation_start": r["start_at"], "reason": reason},
        )


def update_venue(engine: Engine, clock: Clock, principal: Principal, venue_id: int, data: VenueUpdate) -> dict:
    """修改場地。以「合併後的值」檢查開閉館先後；DB 的 CHECK 是最後防線。

    改為維修中／停用（Story 6.4）的鎖順序固定為 member → venue（與建立預約、付款、取消一致，不可反過來）：
    ① 不上鎖讀出受影響預約 → ② 依 member_id 由小到大鎖相關會員 → ③ 鎖 venue → ④ 鎖住後重讀受影響預約 →
    ⑤ 重讀出現第 ② 步沒鎖到的會員，回 409＋最新清單（不在持有 venue 鎖時再鎖會員）→ ⑥ 逐筆取消、退款、通知。
    改 `venue_type` 時最先取得的類型 advisory 鎖在這些之前；只有 `create_venue` 也取該鎖且不再取 member／venue 鎖，不會反向等待。
    其他狀態變更維持：先鎖 venue、不碰會員。
    """
    changes = {f: getattr(data, f) for f in data.model_fields_set - META_FIELDS}
    closing = changes.get("status") in _CLOSING
    with open_uow(engine, clock) as uow:
        if "venue_type" in changes:
            repo.lock_venue_types(uow.session)
        locked_members: set[int] = set()
        if closing:
            for member_id in sorted({r["member_id"] for r in booking.list_affected_reservations(uow, venue_id)}):  # ①②
                identity.lock_member(uow, member_id)
                locked_members.add(member_id)
        current = repo.get_venue(uow.session, venue_id, for_update=True)  # ③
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
        if closing:
            affected = booking.list_affected_reservations(uow, venue_id, for_update=True)  # ④
            if affected:
                unlocked = {r["member_id"] for r in affected} - locked_members  # ⑤
                seen = data.seen_reservations
                mismatch = seen is not None and {(s.id, s.status) for s in seen} != {(r["id"], r["status"]) for r in affected}
                if not data.confirm or unlocked or mismatch:
                    raise DomainError("VENUE_HAS_FUTURE_RESERVATIONS", _affected_details(uow, affected))
                _close_reservations(uow, principal, affected, after["name"], changes["status"])  # ⑥
        return repo.update_venue(uow.session, venue_id, changes)
