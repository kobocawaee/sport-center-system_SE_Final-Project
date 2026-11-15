"""entry：入場紀錄（Story 5.5）。

Revision ID: 0015
Revises: 0014
Create Date: 2026-11-15
"""
from alembic import op
import sqlalchemy as sa

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "entry",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("member_id", sa.BigInteger, sa.ForeignKey("member.id"), nullable=False),
        sa.Column("member_ticket_id", sa.BigInteger, sa.ForeignKey("member_ticket.id"), nullable=False),
        sa.Column("venue_id", sa.BigInteger, sa.ForeignKey("venue.id"), nullable=False),
        sa.Column("entry_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("exit_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("exit_at IS NULL OR exit_at >= entry_at", name="ck_entry_exit_after_entry"),
    )
    # 同一會員在同一場地同時只能有一筆未離場紀錄（並行重複刷卡的最後防線）
    op.create_index(
        "uq_entry_member_venue_inside", "entry", ["member_id", "venue_id"], unique=True,
        postgresql_where=sa.text("exit_at IS NULL"),
    )
    # 在場人數（Story 5.6）與離場查詢用
    op.create_index("ix_entry_venue_inside", "entry", ["venue_id"], postgresql_where=sa.text("exit_at IS NULL"))
    op.create_index("ix_entry_member_ticket", "entry", ["member_ticket_id"])


def downgrade() -> None:
    op.drop_table("entry")
