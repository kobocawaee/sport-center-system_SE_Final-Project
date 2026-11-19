"""營運儀表板的入口 Service（Story 9.1）。只讀；每個端點開一個交易。"""
import calendar
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import Engine

from app.modules.access import public as access
from app.modules.reporting.queries import DashboardQueries
from app.platform.clock import TAIPEI, Clock, taipei_date
from app.platform.errors import DomainError
from app.platform.uow import open_uow

SOURCE_TYPES = ("reservation", "member_ticket", "enrollment")


@dataclass(frozen=True)
class Period:
    date_from: date  # 含
    date_to: date  # 含
    start: datetime  # date_from 00:00（台北）
    end: datetime  # date_to 次日 00:00（台北，不含）

    @property
    def days(self) -> int:
        return (self.date_to - self.date_from).days + 1

    def as_dict(self) -> dict:
        return {"date_from": self.date_from, "date_to": self.date_to, "days": self.days}


def _month_bounds(d: date) -> tuple[date, date]:
    return d.replace(day=1), d.replace(day=calendar.monthrange(d.year, d.month)[1])


def resolve_period(clock: Clock, date_from: date | None, date_to: date | None) -> Period:
    """未指定的一端取「本月」（台北時間）：兩端皆未指定＝本月全月；只給一端則另一端取該日所在月份的月初／月底。"""
    today = taipei_date(clock.now())
    if date_from is None and date_to is None:
        date_from, date_to = _month_bounds(today)
    elif date_from is None:
        date_from = _month_bounds(date_to)[0]
    elif date_to is None:
        date_to = _month_bounds(date_from)[1]
    if date_from > date_to:
        raise DomainError("VALIDATION_ERROR", {"fields": [{"field": "from", "reason": "起日不可晚於迄日"}]})
    return Period(
        date_from,
        date_to,
        datetime.combine(date_from, time.min, tzinfo=TAIPEI),
        datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=TAIPEI),
    )


def _rate(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator else None


def occupancy(engine: Engine, clock: Clock) -> list[dict]:
    """即時在場人數：與 Story 5.9 同一份數字（經 access 公開函式，不另算）。"""
    with open_uow(engine, clock) as uow:
        return access.list_open_entry_occupancy(uow)


def peak_occupancy(intervals: list[dict], start: datetime, end: datetime) -> int:
    """區間掃描：把停留區間裁到 [start, end] 後取同時在場的最大值；尚未離場者算到期間末。
    同一時刻的離場先於入場處理（不算同時在場）。"""
    events: list[tuple[datetime, int]] = []
    for it in intervals:
        a = max(it["entry_at"], start)
        b = min(it["exit_at"], end) if it["exit_at"] is not None else end
        if a < b:
            events += [(a, 1), (b, -1)]
    events.sort(key=lambda e: (e[0], e[1]))
    peak = cur = 0
    for _, delta in events:
        cur += delta
        peak = max(peak, cur)
    return peak


def utilization(engine: Engine, clock: Clock, date_from: date | None, date_to: date | None) -> dict:
    period = resolve_period(clock, date_from, date_to)
    with open_uow(engine, clock) as uow:
        q = DashboardQueries(uow.session)
        reservation_venues = []
        for v in q.reservation_hours(period.date_from, period.date_to):
            daily = (
                datetime.combine(date.min, v["close_time"]) - datetime.combine(date.min, v["open_time"])
            ).total_seconds() / 3600
            open_hours = daily * period.days
            reserved = float(v["reserved_seconds"]) / 3600
            reservation_venues.append(
                {
                    "venue_id": v["venue_id"],
                    "name": v["name"],
                    "open_hours_per_day": daily,
                    "open_hours": open_hours,
                    "reserved_hours": reserved,
                    "reservation_count": v["reservation_count"],
                    "rate": _rate(reserved, open_hours),
                }
            )
        visits = q.entry_visits(period.start, period.end)
        by_venue: dict[int, list[dict]] = {}
        for it in q.entry_intervals(period.start, period.end):
            by_venue.setdefault(it["venue_id"], []).append(it)
        entry_venues = []
        for v in q.entry_venues():
            peak = peak_occupancy(by_venue.get(v["venue_id"], []), period.start, period.end)
            entry_venues.append(
                {
                    "venue_id": v["venue_id"],
                    "name": v["name"],
                    "capacity": v["capacity"],
                    "visits": visits.get(v["venue_id"], 0),
                    "peak_occupancy": peak,
                    "peak_rate": peak / v["capacity"],
                }
            )
    return {"period": period.as_dict(), "reservation_venues": reservation_venues, "entry_venues": entry_venues}


def fill_rate(engine: Engine, clock: Clock, date_from: date | None, date_to: date | None) -> dict:
    period = resolve_period(clock, date_from, date_to)
    with open_uow(engine, clock) as uow:
        rows = DashboardQueries(uow.session).course_fill(period.date_from, period.date_to)
    courses = [{**r, "rate": _rate(r["filled"], r["seat_total"])} for r in rows]
    seats, filled = sum(r["seat_total"] for r in rows), sum(r["filled"] for r in rows)
    return {
        "period": period.as_dict(),
        "courses": courses,
        "session_count": sum(r["session_count"] for r in rows),
        "seat_total": seats,
        "filled": filled,
        "rate": _rate(filled, seats),
    }


def revenue(engine: Engine, clock: Clock, date_from: date | None, date_to: date | None) -> dict:
    period = resolve_period(clock, date_from, date_to)
    with open_uow(engine, clock) as uow:
        totals = DashboardQueries(uow.session).payment_totals(period.start, period.end)
    rows = []
    for source_type in SOURCE_TYPES:
        paid, refunded = totals.get((source_type, "payment"), 0), totals.get((source_type, "refund"), 0)
        rows.append({"source_type": source_type, "payments": paid, "refunds": refunded, "net": paid - refunded})
    return {"period": period.as_dict(), "rows": rows, "total": sum(r["net"] for r in rows)}
