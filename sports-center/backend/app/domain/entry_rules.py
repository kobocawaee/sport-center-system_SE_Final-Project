"""刷卡入場的純函式規則（Story 5.5）：無 I/O、不取時間，時間與今天由呼叫端傳入。

票券有效狀態一律來自 `member_ticket_effective` 的 `effective_status` 欄位（與 `ticket_status.effective_status` 同一組規則），
本模組不重寫過期／用完的條件。
"""
from datetime import datetime, time, timedelta
from typing import Mapping, Sequence
from zoneinfo import ZoneInfo

from app.platform.errors import DomainError

_TAIPEI = ZoneInfo("Asia/Taipei")  # 刻意不 import clock：本模組不得依賴時間來源

_KIND_RANK = {"monthly": 0, "punch_card": 1, "single": 2}


def is_open(now: datetime, open_time: time, close_time: time) -> bool:
    """`open_time ≤ 台北時間 < close_time`（閉館時刻整點已關）。`now` 須為 aware。"""
    t = now.astimezone(_TAIPEI).time().replace(tzinfo=None)
    return open_time <= t < close_time


def pick_ticket(tickets: Sequence[Mapping]) -> Mapping | None:
    """選票：只看 `effective_status == "active"`；月票 → 到期日最早的計次卡 → 單次票（同類同到期日取 id 小）。

    呼叫端已限定為適用該場地的票；無可用票回 None。
    """
    usable = [t for t in tickets if t["effective_status"] == "active"]
    if not usable:
        return None
    return min(usable, key=lambda t: (_KIND_RANK[t["kind"]], t["end_date"], t["id"]))


def invalid_since(ticket: Mapping) -> datetime:
    """票券「失效時刻」：過期＝到期日隔天 00:00（台北）；用完＝最後一次入場時間，查無入場紀錄退回 `created_at`。"""
    if ticket["effective_status"] == "expired":
        return datetime.combine(ticket["end_date"] + timedelta(days=1), time.min, tzinfo=_TAIPEI)
    return ticket.get("last_entry_at") or ticket["created_at"]


def rejection_for(tickets: Sequence[Mapping]) -> DomainError:
    """沒有可用票時的拒絕原因：以「最近失效」的一張決定；已退費視同不存在，沒有其餘票則 `NO_VALID_TICKET`。"""
    candidates = [t for t in tickets if t["effective_status"] in ("expired", "exhausted")]
    if not candidates:
        return DomainError("NO_VALID_TICKET")
    latest = max(candidates, key=lambda t: (invalid_since(t), t["id"]))
    return DomainError("TICKET_EXPIRED" if latest["effective_status"] == "expired" else "TICKET_EXHAUSTED")


def check_opening(status: str, now: datetime, open_time: time, close_time: time) -> None:
    """場地須為 `open` 且在開放時間內；`details` 一律帶 reason 與 HH:MM 的開放時間，狀態優先於時間。"""
    details = {"open_time": open_time.strftime("%H:%M"), "close_time": close_time.strftime("%H:%M")}
    if status != "open":
        raise DomainError("VENUE_CLOSED", {"reason": status, **details})
    if not is_open(now, open_time, close_time):
        raise DomainError("VENUE_CLOSED", {"reason": "outside_hours", **details})

