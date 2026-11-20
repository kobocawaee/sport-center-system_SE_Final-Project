"""營運儀表板的唯讀查詢（Story 9.1，AD-1）。reporting 是唯一可直接 JOIN 多模組資料表的模組；
只做 SELECT，不寫入、不 commit；期間以 [start, end) 的 aware datetime 與台北日期表示。"""
from datetime import date, datetime

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

# 指標定義（(b) 名詞解釋）：占用預約時數與有效人數所計入的狀態
UTILIZATION_RESERVATION_STATUSES = ("confirmed", "in_use", "completed")
FILL_ENROLLMENT_STATUSES = ("enrolled", "attended", "absent")


class DashboardQueries:
    def __init__(self, session: Session):
        self.session = session

    def reservation_hours(self, date_from: date, date_to: date) -> list[dict]:
        """每個預約制場地：開閉館時間與期間內（`use_date`）計入狀態的預約秒數；無預約者秒數為 0。"""
        rows = self.session.execute(
            text(
                "SELECT v.id AS venue_id, v.name, v.open_time, v.close_time, "
                "COALESCE(SUM(EXTRACT(EPOCH FROM (r.end_at - r.start_at))), 0) AS reserved_seconds, "
                "COUNT(r.id) AS reservation_count "
                "FROM venue v LEFT JOIN reservation r ON r.venue_id = v.id "
                "AND r.status IN :statuses AND r.use_date BETWEEN :d1 AND :d2 "
                "WHERE v.usage_mode = 'reservation' GROUP BY v.id ORDER BY v.id"
            ).bindparams(bindparam("statuses", expanding=True)),
            {"statuses": list(UTILIZATION_RESERVATION_STATUSES), "d1": date_from, "d2": date_to},
        ).mappings()
        return [dict(r) for r in rows]

    def entry_venues(self) -> list[dict]:
        """所有入場制場地（不論狀態），依 id。"""
        rows = self.session.execute(
            text("SELECT id AS venue_id, name, capacity FROM venue WHERE usage_mode = 'entry' ORDER BY id")
        ).mappings()
        return [dict(r) for r in rows]

    def entry_visits(self, start: datetime, end: datetime) -> dict[int, int]:
        """期間內（`entry_at` 在 [start, end)）各場地的入場人次。"""
        rows = self.session.execute(
            text("SELECT venue_id, COUNT(*) AS n FROM entry WHERE entry_at >= :s AND entry_at < :e GROUP BY venue_id"),
            {"s": start, "e": end},
        ).all()
        return {venue_id: n for venue_id, n in rows}

    def entry_intervals(self, start: datetime, end: datetime) -> list[dict]:
        """與期間重疊的停留區間（尚未離場者 `exit_at` 為 None），供計算尖峰在場人數。"""
        rows = self.session.execute(
            text(
                "SELECT venue_id, entry_at, exit_at FROM entry "
                "WHERE entry_at < :e AND (exit_at IS NULL OR exit_at > :s) ORDER BY venue_id, entry_at, id"
            ),
            {"s": start, "e": end},
        ).mappings()
        return [dict(r) for r in rows]

    def course_fill(self, date_from: date, date_to: date) -> list[dict]:
        """期間內有未停課場次的各課程：場次數、名額合計（每場 `seat_limit`）與有效人數。"""
        rows = self.session.execute(
            text(
                "SELECT c.id AS course_id, c.name, COUNT(DISTINCT x.id) AS session_count, "
                "c.seat_limit * COUNT(DISTINCT x.id) AS seat_total, COUNT(e.id) AS filled "
                "FROM course c JOIN course_session x ON x.course_id = c.id "
                "AND x.status = 'open' AND x.session_date BETWEEN :d1 AND :d2 "
                "LEFT JOIN enrollment e ON e.session_id = x.id AND e.status IN :statuses "
                "GROUP BY c.id ORDER BY c.id"
            ).bindparams(bindparam("statuses", expanding=True)),
            {"statuses": list(FILL_ENROLLMENT_STATUSES), "d1": date_from, "d2": date_to},
        ).mappings()
        return [dict(r) for r in rows]

    def payment_totals(self, start: datetime, end: datetime) -> dict[tuple[str, str], int]:
        """期間內（`created_at` 在 [start, end)）依 (來源類型, 付款／退款) 的金額合計。"""
        rows = self.session.execute(
            text(
                "SELECT source_type, type, SUM(amount) AS total FROM payment "
                "WHERE created_at >= :s AND created_at < :e GROUP BY source_type, type"
            ),
            {"s": start, "e": end},
        ).all()
        return {(source_type, kind): int(total) for source_type, kind, total in rows}
