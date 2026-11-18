"""violation、suspension：違規紀錄與停權（Story 7.1）。

Revision ID: 0016
Revises: 0015
Create Date: 2026-11-16
"""
from alembic import op
import sqlalchemy as sa

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "violation",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("member_id", sa.BigInteger, sa.ForeignKey("member.id"), nullable=False),
        # 來源多型（場地預約或課程報名），故 source_id 不設外鍵；Epic 8 的課程缺席已預留
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("source_id", sa.BigInteger, nullable=False),
        sa.Column("reason", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("revoke_reason", sa.Text, nullable=True),
        sa.Column("revoked_by", sa.BigInteger, sa.ForeignKey("staff.id"), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("source_type IN ('reservation','enrollment')", name="ck_violation_source_type"),
        sa.CheckConstraint("reason IN ('no_show','absent')", name="ck_violation_reason"),
        # 撤銷欄位一致：未撤銷時三欄皆 NULL；已撤銷時皆非 NULL
        sa.CheckConstraint(
            "(revoked = false AND revoke_reason IS NULL AND revoked_by IS NULL AND revoked_at IS NULL) "
            "OR (revoked = true AND revoke_reason IS NOT NULL AND revoked_by IS NOT NULL AND revoked_at IS NOT NULL)",
            name="ck_violation_revoke_consistent",
        ),
    )
    # 同一來源同時只能有一筆未撤銷違規（不重複記點的最後防線）
    op.create_index(
        "uq_violation_source_active", "violation", ["source_type", "source_id"], unique=True,
        postgresql_where=sa.text("revoked = false"),
    )
    op.create_index("ix_violation_member", "violation", ["member_id", "created_at"])
    op.create_table(
        "suspension",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("member_id", sa.BigInteger, sa.ForeignKey("member.id"), nullable=False),
        sa.Column("start_date", sa.Date, nullable=False),
        sa.Column("end_date", sa.Date, nullable=False),
        sa.Column("cancelled", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("end_date >= start_date", name="ck_suspension_dates"),
    )
    op.create_index("ix_suspension_member", "suspension", ["member_id", "start_date"])


def downgrade() -> None:
    op.drop_table("suspension")
    op.drop_table("violation")
