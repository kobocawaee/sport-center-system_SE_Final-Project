"""notification：站內通知（Story 2.9）

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notification",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("member_id", sa.BigInteger, sa.ForeignKey("member.id"), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        # 事件當下保存的文字：之後規則或名稱變動也不改變已送出的通知
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notification_member_created", "notification", ["member_id", "created_at"])


def downgrade() -> None:
    op.drop_table("notification")
