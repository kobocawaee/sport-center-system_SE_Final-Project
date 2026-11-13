"""category_discount：身分別折扣（Story 2.7）

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "category_discount",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("rate", sa.Numeric(3, 2), nullable=False),
        sa.Column("effective_date", sa.Date, nullable=False),
        sa.CheckConstraint(
            "category IN ('general','senior','disabled','local_resident')", name="ck_category_discount_category"
        ),
        sa.CheckConstraint("rate > 0 AND rate <= 1", name="ck_category_discount_rate"),
        sa.UniqueConstraint("category", "effective_date", name="uq_category_discount_category_date"),
    )
    # 預設折扣（R11：各身分別等價類別，折扣不疊加）；生效日 2000-01-01 使其對任何現實日期都已生效
    op.execute(
        "INSERT INTO category_discount (category, rate, effective_date) VALUES "
        "('general', 1.00, '2000-01-01'), ('senior', 0.50, '2000-01-01'), "
        "('disabled', 0.50, '2000-01-01'), ('local_resident', 0.80, '2000-01-01')"
    )


def downgrade() -> None:
    op.drop_table("category_discount")
