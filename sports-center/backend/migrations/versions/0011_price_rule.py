"""price_rule：場地價格規則（Story 4.3）

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-14
"""
from alembic import op
import sqlalchemy as sa

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "price_rule",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("venue_id", sa.BigInteger, sa.ForeignKey("venue.id"), nullable=False),
        sa.Column("time_type", sa.String(10), nullable=False),
        sa.Column("price", sa.Integer, nullable=False),  # 每小時價格（元）
        sa.Column("effective_date", sa.Date, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("time_type IN ('weekday','holiday')", name="ck_price_rule_time_type"),
        sa.CheckConstraint("price BETWEEN 1 AND 1000000", name="ck_price_rule_price_range"),
        sa.UniqueConstraint("venue_id", "time_type", "effective_date", name="uq_price_rule_venue_type_date"),
    )


def downgrade() -> None:
    op.drop_table("price_rule")
