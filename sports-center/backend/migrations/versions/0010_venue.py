"""venue：場地（Story 4.1）。預約制、入場制、課程制共用。

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "venue",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("venue_type", sa.String(30), nullable=False),  # 已 NFKC＋trim 正規化（R10 計算單位）
        sa.Column("usage_mode", sa.String(20), nullable=False),
        sa.Column("capacity", sa.Integer, nullable=False),
        sa.Column("open_time", sa.Time, nullable=False),
        sa.Column("close_time", sa.Time, nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("usage_mode IN ('reservation','entry','course')", name="ck_venue_usage_mode"),
        sa.CheckConstraint("status IN ('open','maintenance','disabled')", name="ck_venue_status"),
        sa.CheckConstraint("capacity > 0", name="ck_venue_capacity_positive"),
        sa.CheckConstraint("open_time < close_time", name="ck_venue_hours_order"),  # 閉館不跨午夜
    )
    op.create_index("ix_venue_status", "venue", ["status"])


def downgrade() -> None:
    op.drop_table("venue")
