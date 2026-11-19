"""enrollment：唯一索引納入 attended／absent（Story 8.8 code review 修正）

點名後報名狀態變為 attended／absent，舊索引只含 enrolled／waitlisted／pending_payment，
導致同一會員可對同一場次重複報名。索引名稱不變（repository 依名稱捕捉衝突）。

Revision ID: 0020
Revises: 0019
Create Date: 2026-11-19
"""
from alembic import op
import sqlalchemy as sa

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None

_FIVE = "'enrolled','waitlisted','pending_payment','attended','absent'"
_THREE = "'enrolled','waitlisted','pending_payment'"


def _create(statuses: str) -> None:
    op.execute(
        "CREATE UNIQUE INDEX uq_enrollment_active ON enrollment (member_id, session_id) "
        f"WHERE status IN ({statuses})"
    )


def upgrade() -> None:
    # 不自動刪改任何報名資料：已有重複就停下，交給人工處理
    dups = op.get_bind().execute(sa.text(
        "SELECT member_id, session_id, array_agg(id ORDER BY id) AS enrollment_ids, "
        "array_agg(status ORDER BY id) AS statuses "
        f"FROM enrollment WHERE status IN ({_FIVE}) "
        "GROUP BY member_id, session_id HAVING count(*) > 1 ORDER BY member_id, session_id"
    )).all()
    if dups:
        lines = [
            f"  member_id={d.member_id} session_id={d.session_id} enrollment_id={list(d.enrollment_ids)} status={list(d.statuses)}"
            for d in dups
        ]
        raise RuntimeError(
            "enrollment 有同一會員對同一場次的重複報名，無法建立唯一索引；"
            "請人工處理（例如保留一筆、刪除或取消其餘）後再執行 migration：\n" + "\n".join(lines)
        )
    op.execute("DROP INDEX uq_enrollment_active")
    _create(_FIVE)


def downgrade() -> None:
    op.execute("DROP INDEX uq_enrollment_active")
    _create(_THREE)
