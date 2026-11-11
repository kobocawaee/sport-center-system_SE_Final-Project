"""member 與 staff 基本表

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-11
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SEQUENCE member_no_seq START 1")
    op.create_table(
        "member",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column(
            "member_no",
            sa.String(7),
            nullable=False,
            server_default=sa.text("'M' || lpad(nextval('member_no_seq')::text, 6, '0')"),
        ),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("birth_date", sa.Date, nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.Text, nullable=False),
        sa.Column("category", sa.String(20), nullable=False, server_default="general"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("member_no", name="uq_member_member_no"),
        sa.UniqueConstraint("email", name="uq_member_email"),
        sa.CheckConstraint("member_no ~ '^M[0-9]{6}$'", name="ck_member_member_no_format"),
        sa.CheckConstraint(
            "category IN ('general','senior','disabled','local_resident')", name="ck_member_category"
        ),
    )
    op.create_table(
        "staff",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("username", sa.String(50), nullable=False),
        sa.Column("password_hash", sa.Text, nullable=False),
        sa.Column("status", sa.String(10), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("username", name="uq_staff_username"),
        sa.CheckConstraint(
            "role IN ('front_desk','coach','ops_manager','sys_admin')", name="ck_staff_role"
        ),
        sa.CheckConstraint("status IN ('active','disabled')", name="ck_staff_status"),
    )


def downgrade() -> None:
    op.drop_table("staff")
    op.drop_table("member")
    op.execute("DROP SEQUENCE member_no_seq")
