"""category_application：身分別申請（Story 2.6）

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "category_application",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("member_id", sa.BigInteger, sa.ForeignKey("member.id"), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("document_path", sa.Text, nullable=False),
        sa.Column("status", sa.String(10), nullable=False, server_default="pending"),
        sa.Column("reviewer_id", sa.BigInteger, sa.ForeignKey("staff.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reject_reason", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "category IN ('senior','disabled','local_resident')", name="ck_category_application_category"
        ),
        sa.CheckConstraint(
            "status IN ('pending','approved','rejected')", name="ck_category_application_status"
        ),
    )
    # 同一會員同時只能有一筆審核中的申請（FR 1.4）；並行送出時由此約束保證恰一筆成功
    op.create_index(
        "uq_category_application_pending",
        "category_application",
        ["member_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )
    op.create_index("ix_category_application_member_created", "category_application", ["member_id", "created_at"])


def downgrade() -> None:
    op.drop_table("category_application")
