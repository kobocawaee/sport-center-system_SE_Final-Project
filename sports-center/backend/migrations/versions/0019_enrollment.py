"""enrollment：課程報名（Story 8.3）

Revision ID: 0019
Revises: 0018
Create Date: 2026-11-18
"""
from alembic import op
import sqlalchemy as sa

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "enrollment",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("member_id", sa.BigInteger, sa.ForeignKey("member.id"), nullable=False),
        sa.Column("session_id", sa.BigInteger, sa.ForeignKey("course_session.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("enrolled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("amount_payable", sa.Integer, nullable=True),
        sa.Column("payment_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('enrolled','waitlisted','pending_payment','cancelled','attended','absent')",
            name="ck_enrollment_status",
        ),
        sa.CheckConstraint("amount_payable IS NULL OR amount_payable >= 0", name="ck_enrollment_amount"),
    )
    # 同一會員在同一場次只能有一筆有效報名（最終防線）
    op.execute(
        "CREATE UNIQUE INDEX uq_enrollment_active ON enrollment (member_id, session_id) "
        "WHERE status IN ('enrolled','waitlisted','pending_payment')"
    )
    op.create_index("ix_enrollment_session_status", "enrollment", ["session_id", "status", "enrolled_at"])


def downgrade() -> None:
    op.drop_table("enrollment")
