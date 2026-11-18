"""ticket_type：票種（Story 5.1）。

Revision ID: 0013
Revises: 0012
Create Date: 2026-11-15
"""
from alembic import op
import sqlalchemy as sa

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ticket_type",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("venue_id", sa.BigInteger, sa.ForeignKey("venue.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("uses", sa.Integer, nullable=True),  # 只有計次卡有次數
        sa.Column("valid_days", sa.Integer, nullable=False),
        sa.Column("price", sa.Integer, nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('single','punch_card','monthly')", name="ck_ticket_type_kind"),
        sa.CheckConstraint("status IN ('active','inactive')", name="ck_ticket_type_status"),
        sa.CheckConstraint(
            "(kind = 'punch_card' AND uses >= 1) OR (kind <> 'punch_card' AND uses IS NULL)", name="ck_ticket_type_uses"
        ),
        sa.CheckConstraint("valid_days >= 1", name="ck_ticket_type_valid_days"),
        sa.CheckConstraint("price >= 1", name="ck_ticket_type_price"),
    )
    op.create_index("ix_ticket_type_status", "ticket_type", ["status"])


def downgrade() -> None:
    op.drop_table("ticket_type")
