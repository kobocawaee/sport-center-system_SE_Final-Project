"""payment：付款帳本（Story 3.1）。只增不改：trigger 拒絕 UPDATE／DELETE。

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "payment",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("member_id", sa.BigInteger, sa.ForeignKey("member.id"), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("source_id", sa.BigInteger, nullable=False),
        sa.Column("amount", sa.Integer, nullable=False),  # 新台幣元
        sa.Column("type", sa.String(10), nullable=False),
        sa.Column("method", sa.String(20), nullable=False),
        sa.Column("staff_id", sa.BigInteger, sa.ForeignKey("staff.id"), nullable=True),
        sa.Column("idempotency_key", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("source_type IN ('reservation','member_ticket','enrollment')", name="ck_payment_source_type"),
        sa.CheckConstraint("type IN ('payment','refund')", name="ck_payment_type"),
        sa.CheckConstraint("method IN ('online_sim','counter')", name="ck_payment_method"),
        sa.CheckConstraint("amount > 0", name="ck_payment_amount_positive"),
        sa.CheckConstraint("(type = 'payment') = (idempotency_key IS NOT NULL)", name="ck_payment_key_iff_payment"),
        sa.CheckConstraint(
            "type <> 'payment' OR method <> 'counter' OR staff_id IS NOT NULL", name="ck_payment_counter_staff"
        ),
    )
    op.create_index(
        "uq_payment_source_payment", "payment", ["source_type", "source_id"],
        unique=True, postgresql_where=sa.text("type = 'payment'"),
    )
    op.create_index(
        "uq_payment_member_key", "payment", ["member_id", "idempotency_key"],
        unique=True, postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index("ix_payment_member_created", "payment", ["member_id", "created_at"])
    op.create_index("ix_payment_source", "payment", ["source_type", "source_id"])
    op.execute(
        """
        CREATE FUNCTION payment_reject_modify() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'payment ledger is append-only: % rejected', TG_OP;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER payment_no_update_delete BEFORE UPDATE OR DELETE ON payment "
        "FOR EACH ROW EXECUTE FUNCTION payment_reject_modify()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS payment_no_update_delete ON payment")
    op.drop_table("payment")
    op.execute("DROP FUNCTION IF EXISTS payment_reject_modify()")
