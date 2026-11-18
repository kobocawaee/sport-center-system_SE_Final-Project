"""reservation：場地預約（Story 4.4）

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-14
"""
from alembic import op
import sqlalchemy as sa

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

# 占用時段的狀態（EXCLUDE 約束只對這些狀態生效）
_OCCUPYING = "('pending_payment','confirmed','in_use','completed')"


def upgrade() -> None:
    op.create_table(
        "reservation",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("member_id", sa.BigInteger, sa.ForeignKey("member.id"), nullable=False),
        sa.Column("venue_id", sa.BigInteger, sa.ForeignKey("venue.id"), nullable=False),
        sa.Column("use_date", sa.Date, nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("amount_payable", sa.Integer, nullable=False),
        sa.Column("payment_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_reason", sa.String(20), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("end_at > start_at", name="ck_reservation_time_order"),
        sa.CheckConstraint(
            "use_date = (start_at AT TIME ZONE 'Asia/Taipei')::date", name="ck_reservation_use_date"
        ),
        # status：no_show 見 Story 7.1
        sa.CheckConstraint(
            "status IN ('pending_payment','confirmed','in_use','completed','cancelled','no_show')",
            name="ck_reservation_status",
        ),
        # cancel_reason：payment_timeout（Story 4.8）、member_cancelled／staff_cancelled（Story 6.2）、venue_closed（Story 6.4）
        sa.CheckConstraint(
            "cancel_reason IS NULL OR cancel_reason IN "
            "('payment_timeout','member_cancelled','staff_cancelled','venue_closed')",
            name="ck_reservation_cancel_reason",
        ),
        # 待繳費必有期限，否則永遠不會逾期、一直占住時段
        sa.CheckConstraint(
            "status <> 'pending_payment' OR payment_deadline IS NOT NULL", name="ck_reservation_deadline"
        ),
        sa.CheckConstraint("amount_payable >= 0", name="ck_reservation_amount"),
    )
    op.execute(
        "ALTER TABLE reservation ADD CONSTRAINT ex_reservation_no_overlap "
        "EXCLUDE USING gist (venue_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) "
        f"WHERE (status IN {_OCCUPYING})"
    )
    op.create_index("ix_reservation_member_date", "reservation", ["member_id", "use_date"])
    op.create_index("ix_reservation_venue_date", "reservation", ["venue_id", "use_date"])
    op.create_index(
        "ix_reservation_pending_deadline",
        "reservation",
        ["payment_deadline"],
        postgresql_where=sa.text("status = 'pending_payment'"),
    )


def downgrade() -> None:
    op.drop_table("reservation")
