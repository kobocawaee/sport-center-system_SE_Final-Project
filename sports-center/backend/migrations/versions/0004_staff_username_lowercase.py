"""員工帳號一律小寫（Story 2.4）

normalize_username 改為轉小寫後，既有含大寫的員工帳號會無法登入；此處一併轉小寫。
若轉小寫後與其他帳號重複，唯一約束 `uq_staff_username` 會讓 migration 失敗，須人工處理後再升級。

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-13
"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE staff SET username = lower(username) WHERE username <> lower(username)")


def downgrade() -> None:
    pass  # 無法還原原本的大小寫
