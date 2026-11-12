"""password_changed_at 與 login_throttle（Story 2.2）

- member／staff 加 `password_changed_at`：token 簽發時間早於它即視為失效（改密碼後舊 token 作廢）。
- login_throttle：登入失敗計數與鎖定（以 kind＋正規化帳號為單位）。

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-12
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("member", sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("staff", sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "login_throttle",
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("account", sa.String(254), nullable=False),
        sa.Column("failures", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_failure_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("kind", "account", name="pk_login_throttle"),
        sa.CheckConstraint("kind IN ('member','staff')", name="ck_login_throttle_kind"),
    )


def downgrade() -> None:
    op.drop_table("login_throttle")
    op.drop_column("staff", "password_changed_at")
    op.drop_column("member", "password_changed_at")
