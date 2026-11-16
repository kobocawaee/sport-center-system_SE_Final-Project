"""suspension.trigger_violation_id：記錄觸發停權的違規（Story 7.3）。

點數與「造成停權的違規」改以違規 id 判斷，不再用 created_at（同一次排程多筆違規時間相同）。
回填：取該會員 created_at ≤ 停權 created_at 的最大違規 id；找不到者直接中止，不刪資料。

Revision ID: 0017
Revises: 0016
Create Date: 2026-11-17
"""
from alembic import op
import sqlalchemy as sa

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("suspension", sa.Column("trigger_violation_id", sa.BigInteger, nullable=True))
    op.execute(
        "UPDATE suspension s SET trigger_violation_id = ("
        "SELECT max(v.id) FROM violation v WHERE v.member_id = s.member_id AND v.created_at <= s.created_at)"
    )
    orphan = op.get_bind().execute(sa.text("SELECT count(*) FROM suspension WHERE trigger_violation_id IS NULL")).scalar_one()
    if orphan:
        raise RuntimeError(f"有 {orphan} 筆停權找不到可回填的觸發違規，請先人工處理再升級（不自動刪除資料）")
    op.alter_column("suspension", "trigger_violation_id", nullable=False)
    op.create_foreign_key(
        "fk_suspension_trigger_violation", "suspension", "violation", ["trigger_violation_id"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint("fk_suspension_trigger_violation", "suspension", type_="foreignkey")
    op.drop_column("suspension", "trigger_violation_id")
