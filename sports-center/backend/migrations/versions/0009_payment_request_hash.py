"""payment 加 request_hash：Idempotency-Key 回放時比對請求內容（Story 3.2）。

不動 trigger 與既有約束；退款列為 NULL。

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("payment", sa.Column("request_hash", sa.String(64), nullable=True))


def downgrade() -> None:
    op.drop_column("payment", "request_hash")
