"""member_ticket：會員票券與有效狀態函式（Story 5.2）。

Revision ID: 0014
Revises: 0013
Create Date: 2026-11-15
"""
from alembic import op
import sqlalchemy as sa

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

# 有效狀態（與 app/domain/ticket_status.effective_status 同一組規則，兩者以測試逐列比對）：
# 已退費 → 已過期（今天晚於到期日）→ 次數用完（剩 0 次）→ 有效
_FUNCTION = """
CREATE FUNCTION member_ticket_effective(on_date date)
RETURNS TABLE (
    id bigint, member_id bigint, ticket_type_id bigint, venue_id bigint, kind varchar,
    total_uses integer, remaining_uses integer, start_date date, end_date date,
    status varchar, amount_payable integer, created_at timestamptz, effective_status text
)
LANGUAGE sql STABLE AS $$
    SELECT mt.id, mt.member_id, mt.ticket_type_id, mt.venue_id, mt.kind,
           mt.total_uses, mt.remaining_uses, mt.start_date, mt.end_date,
           mt.status, mt.amount_payable, mt.created_at,
           CASE
               WHEN mt.status = 'refunded' THEN 'refunded'
               WHEN on_date > mt.end_date THEN 'expired'
               WHEN mt.remaining_uses = 0 THEN 'exhausted'
               ELSE 'active'
           END
    FROM member_ticket mt
$$
"""


def upgrade() -> None:
    op.create_table(
        "member_ticket",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("member_id", sa.BigInteger, sa.ForeignKey("member.id"), nullable=False),
        sa.Column("ticket_type_id", sa.BigInteger, sa.ForeignKey("ticket_type.id"), nullable=False),
        # 購買當下從票種複製：票種之後改場地或類型，不影響已售出的票券
        sa.Column("venue_id", sa.BigInteger, sa.ForeignKey("venue.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("total_uses", sa.Integer, nullable=True),  # 月票為 NULL
        sa.Column("remaining_uses", sa.Integer, nullable=True),  # 月票為 NULL
        sa.Column("start_date", sa.Date, nullable=False),
        sa.Column("end_date", sa.Date, nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("amount_payable", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('single','punch_card','monthly')", name="ck_member_ticket_kind"),
        sa.CheckConstraint("status IN ('active','refunded')", name="ck_member_ticket_status"),
        sa.CheckConstraint("remaining_uses IS NULL OR remaining_uses >= 0", name="ck_member_ticket_remaining"),
        # 次數依類型：月票皆 NULL；單次票 1 次；計次卡 ≥1 次，剩餘不得超過總次數
        sa.CheckConstraint(
            "(kind = 'monthly' AND total_uses IS NULL AND remaining_uses IS NULL) "
            "OR (kind = 'single' AND total_uses IS NOT NULL AND total_uses = 1 "
            "AND remaining_uses IS NOT NULL AND remaining_uses BETWEEN 0 AND 1) "
            "OR (kind = 'punch_card' AND total_uses IS NOT NULL AND total_uses >= 1 AND remaining_uses IS NOT NULL "
            "AND remaining_uses BETWEEN 0 AND total_uses)",
            name="ck_member_ticket_uses",
        ),
        sa.CheckConstraint("end_date >= start_date", name="ck_member_ticket_dates"),
        sa.CheckConstraint("amount_payable >= 0", name="ck_member_ticket_amount"),
    )
    op.create_index("ix_member_ticket_member_status", "member_ticket", ["member_id", "status"])
    op.execute(_FUNCTION)


def downgrade() -> None:
    op.execute("DROP FUNCTION member_ticket_effective(date)")
    op.drop_table("member_ticket")
