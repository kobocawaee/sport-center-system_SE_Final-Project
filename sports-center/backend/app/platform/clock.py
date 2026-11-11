"""時間唯一來源（AD-4）。Service、Domain、排程一律經 Clock，不得直接取系統時間。

此檔是全專案唯一允許呼叫 `datetime.now(` 的地方（守門測試掃描其餘檔案）。
"""
from datetime import date, datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

from fastapi import Request

from app.platform.settings import Settings

TAIPEI = ZoneInfo("Asia/Taipei")


class Clock(Protocol):
    def now(self) -> datetime:
        """回傳 Asia/Taipei 的 aware datetime。"""
        ...


class SystemClock:
    """唯讀的真實時間。production 只會建立這一種。"""

    def now(self) -> datetime:
        return datetime.now(TAIPEI)


class FixedClock:
    """固定時間，供測試使用；可用 `set`／`advance` 手動調整以模擬「基準時鐘前進」。"""

    def __init__(self, at: datetime):
        self._at = _to_taipei(at)

    def now(self) -> datetime:
        return self._at

    def set(self, at: datetime) -> None:
        self._at = _to_taipei(at)

    def advance(self, delta: timedelta) -> None:
        self._at += delta


class OffsetClock:
    """基準時鐘 + 偏移量；只存 offset，時間會隨基準時鐘（預設為真實時間）繼續流動。

    僅 dev tools 啟用時才會被建立，狀態在記憶體，因此只能單 worker。
    需要時間完全固定的自動測試請改用 FixedClock。
    """

    def __init__(self, base: Clock | None = None):
        self._base: Clock = base or SystemClock()
        self._offset = timedelta(0)

    def now(self) -> datetime:
        return self._base.now() + self._offset

    def set(self, target: datetime) -> None:
        self._offset = _to_taipei(target) - self._base.now()

    def advance(self, delta: timedelta) -> None:
        self._offset += delta

    def reset(self) -> None:
        self._offset = timedelta(0)


def _to_taipei(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        raise ValueError("時間必須帶時區")
    return dt.astimezone(TAIPEI)


def taipei_date(dt: datetime) -> date:
    """把 aware datetime 換算成台北日期（NFR-8）。"""
    return _to_taipei(dt).date()


def build_clock(settings: Settings) -> Clock:
    """production 只建 SystemClock；OffsetClock 僅在 dev tools 啟用時才被建立。"""
    return OffsetClock() if settings.dev_tools_enabled else SystemClock()


def get_clock(request: Request) -> Clock:
    return request.app.state.clock
