"""違規記點（Story 7.1）、點數與自動停權（Story 7.2）。"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from app.modules.compliance import repository as repo
from app.modules.identity import public as identity
from app.platform.clock import taipei_date
from app.platform.auth import Principal
from app.platform.errors import DomainError
from app.platform.permissions import allows
from app.platform.uow import UnitOfWork, open_uow

_SOURCE_TYPES = ("reservation", "enrollment")
_REASONS = ("no_show", "absent")


@dataclass(frozen=True)
class ActiveSuspension:
    """目前生效的停權（Story 7.4 起為具名型別，他模組不必依賴 SQL 欄位名）。"""

    id: int
    start_date: date
    end_date: date
    trigger_violation_id: int


def points(uow: UnitOfWork, member_id: int) -> int:
    """會員目前點數（派生值）：只計最近一次未取消停權之後、未撤銷的違規。7.3、7.4 沿用這一份算法。"""
    return repo.count_points(uow.session, member_id)


def active_suspension(uow: UnitOfWork, member_id: int, today: date) -> ActiveSuspension | None:
    """`start_date ≤ today ≤ end_date` 且未取消的停權（含 `end_date`）；期滿自動解除，不靠排程。"""
    row = repo.find_active_suspension(uow.session, member_id, today)
    if row is None:
        return None
    return ActiveSuspension(row["id"], row["start_date"], row["end_date"], row["trigger_violation_id"])


def assert_not_suspended(uow: UnitOfWork, member_id: int, today: date) -> None:
    """停權中拋 422 `SUSPENDED`（details.end_date 為 ISO 日期）。預約與（Epic 8）報名、候補呼叫。"""
    s = active_suspension(uow, member_id, today)
    if s is not None:
        raise DomainError("SUSPENDED", {"end_date": s.end_date.isoformat()})


def _evaluate_suspension(uow: UnitOfWork, member_id: int, trigger_violation_id: int) -> None:
    """點數達門檻且目前不在停權中，才建立停權並通知。呼叫端須已在會員鎖內（見 `record_violation`）。"""
    today = taipei_date(uow.now)
    if active_suspension(uow, member_id, today) is not None:
        return  # 停權中再記點：不延長、不新增停權列
    if points(uow, member_id) < int(uow.rules.get("suspension_threshold")):
        return
    end_date = today + timedelta(days=int(uow.rules.get("suspension_days")) - 1)  # 結束日含當天
    repo.insert_suspension(uow.session, member_id, today, end_date, uow.now, trigger_violation_id)
    uow.notifier.notify(uow, member_id, "suspension_started", {"end_date": end_date})


def record_violation(
    uow: UnitOfWork,
    member_id: int,
    source_type: str,
    source_id: int,
    reason: str,
    now: datetime,
    source_name: str,
    occurred_at: datetime,
) -> int | None:
    """同交易寫入違規（1 點）、通知 `violation_recorded`，再呼叫停權判定。回傳違規 id。

    同來源已有未撤銷違規時被 partial unique 擋下：回 None，不重複記點、不通知。
    `source_name`、`occurred_at` 由呼叫端傳入（compliance 不能引用 booking，查不到場地名稱與預約時間）。
    呼叫端須已鎖住會員列；通知失敗會向上拋，由呼叫端的交易整筆回滾。
    `now` 必須等於 `uow.now`：違規 created_at 與停權的 created_at、日期同一時間點；不同就拋 ValueError。
    點數與停權觸發集合以違規 id 判斷（Story 7.3），停權寫入本次違規 id（trigger_violation_id）。"""
    if now != uow.now:
        raise ValueError("違規時間必須與交易時間相同，點數歸零依賴兩者一致")
    if source_type not in _SOURCE_TYPES or reason not in _REASONS:
        raise ValueError("違規來源類型或原因不在允許的值內")
    identity.lock_member(uow, member_id)  # 鎖內判斷停權，並行達門檻只會有一筆停權（與呼叫端重複鎖無妨）
    vid = repo.insert_violation(uow.session, member_id, source_type, source_id, reason, now)
    if vid is None:
        return None
    payload = {
        "reason": reason,
        "source_name": source_name,
        "occurred_at": occurred_at,
        "total_points": points(uow, member_id),
    }
    uow.notifier.notify(uow, member_id, "violation_recorded", payload)
    _evaluate_suspension(uow, member_id, vid)
    return vid


def _revoke(uow: UnitOfWork, violation_id: int, staff_id: int, reason: str) -> dict:
    """撤銷一筆違規；被撤銷者若在「最近一次未取消且仍在期內的停權」的觸發集合內，一併取消該停權。

    鎖順序 member → violation → suspension（與記點一致）。觸發集合＝id ≤ 該停權 trigger_violation_id 且
    id > 上一次未取消停權的 trigger_violation_id。撤銷後不自動重新停權，下一次記點才判斷。
    已期滿的停權不動（取消會讓其餘違規重新計入點數，下一筆違規就立刻二次停權）。"""
    peek = repo.get_violation(uow.session, violation_id)  # 不加鎖，只為取 member_id 以便先鎖會員
    if peek is None:
        raise DomainError("NOT_FOUND")
    identity.lock_member(uow, peek["member_id"])
    v = repo.get_violation(uow.session, violation_id, for_update=True)
    if v["revoked"]:
        raise DomainError("ALREADY_REVOKED")
    repo.mark_revoked(uow.session, violation_id, staff_id, reason, uow.now)
    s = repo.lock_latest_suspension(uow.session, v["member_id"])
    if s is not None and s["start_date"] <= taipei_date(uow.now) <= s["end_date"]:
        if s["previous_trigger_id"] < violation_id <= s["trigger_violation_id"]:
            repo.cancel_suspension(uow.session, s["id"])
    return v


def revoke_by_source(
    uow: UnitOfWork, source_type: str, source_id: int, actor: int, reason: str
) -> int | None:
    """依來源撤銷未撤銷的違規（Story 8.8 教練點名更正用；不檢查 `revoke_violation`，`actor` 為員工 id）。

    呼叫端須先 `identity.lock_member`（鎖順序 member → 場地／課程場次 → …，否則 `_revoke` 內才鎖會員可能死結）。
    找不到未撤銷的同來源違規時不報錯，回 None、不變更任何資料；成功回違規 id。撤銷邏輯與端點共用 `_revoke`。"""
    reason = reason.strip()
    if not reason:
        raise DomainError("REASON_REQUIRED")
    v = repo.find_unrevoked_by_source(uow.session, source_type, source_id)
    if v is None:
        return None
    try:
        _revoke(uow, v["id"], actor, reason)
    except DomainError as exc:
        if exc.code == "ALREADY_REVOKED":  # 並行下被別人先撤銷
            return None
        raise
    return v["id"]


def revoke_violation(engine, clock, principal: Principal, violation_id: int, reason: str) -> dict:
    """員工撤銷（入口 Service）。權限由路由 `require("revoke_violation")` 擋；`reason` 空白 → 422。"""
    reason = reason.strip()
    if not reason:
        raise DomainError("REASON_REQUIRED")
    with open_uow(engine, clock) as uow:
        _revoke(uow, violation_id, principal.id, reason)
        return repo.get_violation_view(uow.session, violation_id)


def _summary(uow: UnitOfWork, member_id: int) -> dict:
    """點數與停權結束日；只經 `points()`、`active_suspension`（已取消、已期滿都是 None），前端不再判斷。"""
    s = active_suspension(uow, member_id, taipei_date(uow.now))
    return {"violation_points": points(uow, member_id), "suspension_end_date": s.end_date if s else None}


def my_summary(engine, clock, principal: Principal) -> dict:
    """會員本人的點數與停權（Story 7.4，取代 epics 的 GET /members/me 加欄位）；只限會員，員工 403。"""
    if principal.kind != "member":
        raise DomainError("FORBIDDEN")
    with open_uow(engine, clock) as uow:
        return _summary(uow, principal.id)


def member_summary(engine, clock, principal: Principal, member_id: int) -> dict:
    """員工查會員的點數與停權（`revoke_violation`；會員一律 403，含查自己）；會員不存在 404。"""
    if principal.kind == "member" or not allows(principal, "revoke_violation"):
        raise DomainError("FORBIDDEN")
    with open_uow(engine, clock) as uow:
        if member_id not in identity.list_member_briefs(uow, [member_id]):
            raise DomainError("NOT_FOUND")
        return _summary(uow, member_id)


def list_violations(engine, clock, principal: Principal, member: str | None) -> dict:
    """違規查詢。會員只看本人（帶他人編號 403）；具 revoke_violation 的員工依 member 查（缺 400、查無 404）；其他 403。"""
    see_all = allows(principal, "revoke_violation")
    if not see_all and principal.kind != "member":
        raise DomainError("FORBIDDEN")
    with open_uow(engine, clock) as uow:
        if see_all:
            if member is None:
                raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "member", "reason": "必填"}]})
            m = identity.find_member_by_no_or_qr(uow, member)
            if m is None:
                raise DomainError("NOT_FOUND")
            member_id = m["id"]
            brief = {"id": m["id"], "member_no": m["member_no"], "name": m["name"]}
        else:
            member_id = principal.id
            brief = identity.list_member_briefs(uow, [member_id]).get(member_id)
            if member is not None and member != (brief or {}).get("member_no"):
                raise DomainError("FORBIDDEN")
        items = repo.list_violations(uow.session, member_id)
    if not see_all:
        for i in items:
            i["revoked_by_name"] = None
    return {"member": brief, "items": items}
